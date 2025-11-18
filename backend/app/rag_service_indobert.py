import os
import json
import faiss
import numpy as np
import torch
import re
from transformers import AutoTokenizer, AutoModel
from typing import List, Dict, Any, Tuple


class IndoBERTRAGService:
    """
    RAG Service using IndoBERT for Indonesian text embeddings
    Replaces sentence-transformers with HuggingFace transformers
    """

    def __init__(self, index_path: str, metadata_path: str, model_name: str = "indobenchmark/indobert-base-p1"):
        """Initialize the RAG service with IndoBERT."""
        
        # Set device
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        print(f"Using device: {self.device}")
        
        # Load the FAISS index
        if os.path.exists(index_path):
            self.index = faiss.read_index(index_path)
            print(f"Loaded FAISS index with {self.index.ntotal} vectors from {index_path}")
        else:
            raise FileNotFoundError(f"FAISS index not found at {index_path}")
        
        # Load the metadata
        if os.path.exists(metadata_path):
            with open(metadata_path, 'r', encoding='utf-8') as f:
                self.metadata = json.load(f)
            print(f"Loaded metadata for {len(self.metadata)} entries from {metadata_path}")
        else:
            raise FileNotFoundError(f"Metadata file not found at {metadata_path}")
        
        # Load IndoBERT model and tokenizer
        self.model_name = model_name
        print(f"Loading {model_name}...")
        
        # Use safe parameters for model loading
        self.tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=False, use_fast=True)
        self.model = AutoModel.from_pretrained(model_name, trust_remote_code=False)
        self.model.to(self.device)
        self.model.eval()
        
        print(f"RAG Service initialized successfully with {model_name}")

    def preprocess_for_embedding(self, text: str) -> str:
        """
        Preprocess text for embedding (must match preprocessing used during indexing)
        
        Args:
            text: Input text
            
        Returns:
            Preprocessed text
        """
        if not text or not isinstance(text, str):
            return ""
        
        # Convert to lowercase
        text = text.lower()
        
        # Replace comma with period in decimal numbers
        text = re.sub(r'(\d+),(\d+)', r'\1.\2', text)
        
        # Handle missing values consistently
        patterns = [
            (r'(sebesar|adalah|senilai|mencapai) nan\.?', r'\1 tidak tersedia.'),
            (r'(sebesar|adalah|senilai|mencapai) tidak ada data\.?', r'\1 tidak tersedia.'),
            (r'nan(?!\w)', 'tidak tersedia'),
            (r'tidak ada data', 'tidak tersedia'),
        ]
        
        for pattern, replacement in patterns:
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        return text

    def mean_pooling(self, model_output, attention_mask):
        """
        Apply mean pooling to get sentence embeddings
        
        Args:
            model_output: Output from the IndoBERT model
            attention_mask: Attention mask from tokenizer
            
        Returns:
            Mean pooled sentence embeddings
        """
        token_embeddings = model_output[0]  # First element contains all token embeddings
        input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
        return torch.sum(token_embeddings * input_mask_expanded, 1) / torch.clamp(input_mask_expanded.sum(1), min=1e-9)

    def embed_query(self, query: str) -> np.ndarray:
        """
        Embed a query using IndoBERT
        
        Args:
            query: The user question
            
        Returns:
            Query embedding as numpy array
        """
        # Validate input
        if not query or not isinstance(query, str):
            # Return zero vector for invalid input
            return np.zeros((1, 768), dtype=np.float32)
        
        # Preprocess the query
        processed_query = self.preprocess_for_embedding(query)
        
        # Handle empty processed query
        if not processed_query.strip():
            return np.zeros((1, 768), dtype=np.float32)
        
        # Tokenize
        encoded_input = self.tokenizer(
            processed_query,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors='pt'
        ).to(self.device)
        
        # Get embeddings
        with torch.no_grad():
            model_output = self.model(**encoded_input)
            sentence_embedding = self.mean_pooling(model_output, encoded_input['attention_mask'])
            
            # Normalize for cosine similarity
            sentence_embedding = torch.nn.functional.normalize(sentence_embedding, p=2, dim=1)
        
        return sentence_embedding.cpu().numpy()

    def embed_batch(self, texts: List[str], batch_size: int = 16) -> np.ndarray:
        """
        Embed multiple texts in batches for efficiency
        
        Args:
            texts: List of texts to embed
            batch_size: Batch size for processing
            
        Returns:
            Embeddings as numpy array
        """
        if not texts:
            return np.array([]).reshape(0, 768)
        
        # Validate and clean input texts
        validated_texts = []
        for text in texts:
            if text is None:
                validated_texts.append("")
            elif not isinstance(text, str):
                validated_texts.append(str(text))
            else:
                validated_texts.append(text)
        
        embeddings = []
        
        # Process in batches
        for start_idx in range(0, len(validated_texts), batch_size):
            end_idx = min(start_idx + batch_size, len(validated_texts))
            batch_texts = [self.preprocess_for_embedding(text) for text in validated_texts[start_idx:end_idx]]
            
            # Ensure all batch texts are strings
            batch_texts = [str(text) if text is not None else "" for text in batch_texts]
            
            try:
                # Tokenize batch
                encoded_input = self.tokenizer(
                    batch_texts,
                    padding=True,
                    truncation=True,
                    max_length=512,
                    return_tensors='pt'
                ).to(self.device)
                
                # Get embeddings
                with torch.no_grad():
                    model_output = self.model(**encoded_input)
                    batch_embeddings = self.mean_pooling(model_output, encoded_input['attention_mask'])                    
                    # Normalize for cosine similarity
                    batch_embeddings = torch.nn.functional.normalize(batch_embeddings, p=2, dim=1)
                
                embeddings.append(batch_embeddings.cpu().numpy())
                
            except Exception as e:
                print(f"Error processing batch {start_idx}-{end_idx}: {str(e)}")
                # Return zero vectors for this batch
                batch_size_actual = end_idx - start_idx
                zero_batch = np.zeros((batch_size_actual, 768), dtype=np.float32)
                embeddings.append(zero_batch)
        
        if embeddings:
            return np.vstack(embeddings)
        else:
            return np.array([]).reshape(0, 768)

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Search for similar documents using the query.
        
        Args:
            query: User query string
            top_k: Number of top results to return
            
        Returns:
            List of dictionaries containing document info and similarity scores
        """
        # Input validation
        if not query or not isinstance(query, str):
            return []
        
        if top_k <= 0:
            return []
        
        # Limit top_k to available documents
        top_k = min(top_k, len(self.metadata))
        
        try:
            # Get query embedding
            query_embedding = self.embed_query(query)
            
            # Handle zero vector (invalid query)
            if np.allclose(query_embedding, 0):
                print("Warning: Query resulted in zero embedding")
                return []
            
            # Search in FAISS index
            scores, indices = self.index.search(query_embedding, top_k)
              # Prepare results
            results = []
            for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
                if idx >= 0 and idx < len(self.metadata):  # Valid index
                    # Convert FAISS distance to similarity score
                    similarity = 1.0 / (1.0 + score)
                    
                    # Get text and metadata from the JSON structure
                    content = self.metadata[idx].get('text', '')
                    metadata_info = self.metadata[idx].get('metadata', {})
                    source = metadata_info.get('sumber', 'Unknown')
                    
                    result = {
                        'rank': i + 1,
                        'score': float(similarity),  # Use converted similarity
                        'content': content,
                        'source': source,
                        'metadata': metadata_info
                    }
                    results.append(result)
            
            return results
            
        except Exception as e:
            print(f"Error during search: {str(e)}")
            return []
    
    def search_detailed(self, query: str, top_k: int = 5, threshold: float = 0.0) -> List[Dict[str, Any]]:
        """
        Search for similar documents and return detailed results with metadata.
        
        Args:
            query: Search query
            top_k: Number of top results to return
            threshold: Minimum similarity threshold
            
        Returns:
            List of detailed search results with metadata including "sumber" field        """
        if not query or not isinstance(query, str):
            return []

        if top_k <= 0:
            return []

        top_k = min(top_k, len(self.metadata))

        try:
            # Enhance query for better semantic matching
            enhanced_query = self.enhance_query_for_search(query)
            print(f"Original query: {query}")
            print(f"Enhanced query: {enhanced_query}")
            
            query_embedding = self.embed_query(enhanced_query)

            if np.allclose(query_embedding, 0):
                print("Warning: Query resulted in zero embedding")
                # Fallback to original query
                query_embedding = self.embed_query(query)
                if np.allclose(query_embedding, 0):
                    return []

            scores, indices = self.index.search(query_embedding, top_k)

            results = []
            for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
                # FAISS returns distances (lower = more similar)
                # Convert to similarity score (higher = more similar)
                similarity = 1.0 / (1.0 + score)  # Convert distance to similarity
                
                if similarity < threshold:  # Now threshold works correctly
                    continue
                    
                if idx >= 0 and idx < len(self.metadata):
                    # Get the text content from the metadata structure
                    content = self.metadata[idx].get("text", "")
                    metadata_info = self.metadata[idx].get("metadata", {})
                    
                    # Use "sumber" field from metadata, fallback to "source" then "Unknown source"
                    source = metadata_info.get("sumber", metadata_info.get("source", "Unknown source"))
                    
                    result = {
                        "rank": i + 1,
                        "score": float(similarity),  # Use converted similarity score
                        "content": content,
                        "source": source,
                        "metadata": metadata_info,  # Include all metadata including "sumber"
                    }
                    results.append(result)

            return results

        except Exception as e:
            print(f"Error during search: {str(e)}")
            return []

    def get_service_info(self) -> Dict[str, Any]:
        """
        Get information about the RAG service configuration.
        
        Returns:
            Dictionary containing service information
        """
        return {
            'model_name': self.model_name,
            'device': str(self.device),
            'vector_count': self.index.ntotal if hasattr(self, 'index') else 0,
            'metadata_count': len(self.metadata) if hasattr(self, 'metadata') else 0,
            'embedding_dimension': 768,
            'service_type': 'IndoBERT-based RAG Service'
        }

    def validate_service(self) -> Dict[str, bool]:
        """
        Validate that all components are properly loaded.
        
        Returns:
            Dictionary with validation results
        """
        validation = {
            'model_loaded': hasattr(self, 'model') and self.model is not None,
            'tokenizer_loaded': hasattr(self, 'tokenizer') and self.tokenizer is not None,
            'index_loaded': hasattr(self, 'index') and self.index is not None,
            'metadata_loaded': hasattr(self, 'metadata') and self.metadata is not None,
            'device_available': torch.cuda.is_available() if str(self.device) == 'cuda' else True
        }
        
        validation['all_components_ready'] = all(validation.values())
        
        return validation

    def enhance_query_for_search(self, query: str) -> str:
        """
        Enhance query for better semantic search by expanding common abbreviations
        and adding context-relevant terms.
        
        Args:
            query: Original user query
            
        Returns:
            Enhanced query string
        """
        enhanced = query.lower().strip()
        
        # Expand common BPS abbreviations
        replacements = {
            'ipm': 'indeks pembangunan manusia ipm',
            'pdrb': 'produk domestik regional bruto pdrb',
            'ikt': 'indeks kemahalan tempat ikt',
            'ipg': 'indeks pembangunan gender ipg',
            'bps': 'badan pusat statistik bps',
            'jakarta': 'dki jakarta jakarta',
            'jawa barat': 'jawa barat jabar',
            'jawa timur': 'jawa timur jatim',
            'sumatra': 'sumatera sumatra',
            'kemiskinan': 'kemiskinan garis kemiskinan penduduk miskin',
            'pengangguran': 'pengangguran tingkat pengangguran terbuka tpt',
            'jambi': 'jambi provinsi jambi'
        }
        
        for abbrev, expansion in replacements.items():
            if abbrev in enhanced:
                enhanced = enhanced.replace(abbrev, expansion)
        
        # Handle comparison queries - expand to search for both entities
        comparison_keywords = ['bandingkan', 'perbandingan', 'versus', 'vs', 'dengan', 'dan']
        is_comparison = any(keyword in enhanced for keyword in comparison_keywords)
        
        if is_comparison:
            # Extract entities being compared
            entities = []
            provinces = ['jakarta', 'jawa barat', 'jawa timur', 'jambi', 'sumatera', 'bali', 'yogyakarta', 'kalimantan', 'sulawesi']
            
            for province in provinces:
                if province in enhanced:
                    entities.append(province)
            
            if len(entities) >= 2:
                # Create separate queries for each entity to get better retrieval
                entity_expansions = []
                for entity in entities:
                    entity_query = enhanced.replace('bandingkan', '').replace('perbandingan', '')
                    entity_query = entity_query.replace('dengan', '').replace('versus', '').replace('vs', '')
                    entity_query = f"{entity_query} {entity}"
                    entity_expansions.append(entity_query.strip())
                
                enhanced = ' '.join(entity_expansions) + ' perbandingan analisis komparasi'
        
        # Add context terms for better retrieval
        if any(term in enhanced for term in ['2020', '2021', '2022', '2023', '2024']):
            enhanced += ' tahun periode'
        
        return enhanced

    def search_with_enhanced_query(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Search for similar documents using an enhanced query.
        
        Args:
            query: User query string
            top_k: Number of top results to return
            
        Returns:
            List of dictionaries containing document info and similarity scores
        """
        # Input validation
        if not query or not isinstance(query, str):
            return []
        
        if top_k <= 0:
            return []
        
        # Limit top_k to available documents
        top_k = min(top_k, len(self.metadata))
        
        try:
            # Enhance the query
            enhanced_query = self.enhance_query_for_search(query)
            
            # Get query embedding for the enhanced query
            query_embedding = self.embed_query(enhanced_query)
            
            # Handle zero vector (invalid query)
            if np.allclose(query_embedding, 0):
                print("Warning: Enhanced query resulted in zero embedding")
                return []
            
            # Search in FAISS index
            scores, indices = self.index.search(query_embedding, top_k)
              # Prepare results
            results = []
            for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
                if idx >= 0 and idx < len(self.metadata):  # Valid index
                    # Convert FAISS distance to similarity score
                    similarity = 1.0 / (1.0 + score)
                    
                    # Get text and metadata from the JSON structure
                    content = self.metadata[idx].get('text', '')
                    metadata_info = self.metadata[idx].get('metadata', {})
                    source = metadata_info.get('sumber', 'Unknown')
                    
                    result = {
                        'rank': i + 1,
                        'score': float(similarity),  # Use converted similarity
                        'content': content,
                        'source': source,
                        'metadata': metadata_info
                    }
                    results.append(result)
            
            return results
            
        except Exception as e:
            print(f"Error during enhanced search: {str(e)}")
            return []
    
    def search_for_comparison(self, query: str, top_k: int = 5, threshold: float = 0.0) -> List[Dict[str, Any]]:
        """
        Special search method for comparison queries that ensures we get context for all entities.
        
        Args:
            query: Comparison query (e.g., "bandingkan kemiskinan Jakarta dengan Jambi")
            top_k: Number of results per entity
            threshold: Minimum similarity threshold
            
        Returns:
            Combined results from all entities in the comparison
        """
        # Check if this is a comparison query
        comparison_keywords = ['bandingkan', 'perbandingan', 'versus', 'vs', 'dengan']
        is_comparison = any(keyword in query.lower() for keyword in comparison_keywords)
        
        if not is_comparison:
            # Use regular search for non-comparison queries
            return self.search_detailed(query, top_k, threshold)
        
        # Extract entities from comparison query
        entities = []
        provinces = ['jakarta', 'jawa barat', 'jawa timur', 'jambi', 'sumatera', 'bali', 'yogyakarta', 'dki jakarta']
        
        query_lower = query.lower()
        for province in provinces:
            if province in query_lower:
                entities.append(province)
        
        if len(entities) < 2:
            # Fallback to regular search if we can't identify entities
            return self.search_detailed(query, top_k, threshold)
        
        # Search for each entity separately
        all_results = []
        base_query = query.lower()
        
        # Remove comparison words to get the base topic
        for comp_word in comparison_keywords:
            base_query = base_query.replace(comp_word, '')
        
        for entity in entities:
            # Create specific query for this entity
            entity_query = f"{base_query} {entity}".strip()
            entity_results = self.search_detailed(entity_query, top_k//2 + 1, threshold)
            
            # Tag results with entity for better tracking
            for result in entity_results:
                result['comparison_entity'] = entity
                all_results.append(result)
        
        # Sort by score and return top results
        all_results.sort(key=lambda x: x['score'], reverse=True)
        return all_results[:top_k]
