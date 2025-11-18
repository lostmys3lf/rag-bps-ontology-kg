"""
LLM Service for Knowledge Graph RAG system
Handles prompt engineering and response generation using OpenAI API
"""

import openai
from typing import List, Dict, Any, Optional
import logging
from dataclasses import dataclass
import json
from kg_query import KGQueryResult

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Response from LLM service"""
    answer: str
    reasoning: str
    confidence: float
    sources: List[str]
    metadata: Dict[str, Any]


class KnowledgeGraphLLMService:
    """
    LLM service specifically designed for Knowledge Graph RAG responses
    """
    
    def __init__(self, api_key: str, model: str = "gpt-3.5-turbo", 
                 max_tokens: int = 1000, temperature: float = 0.2):
        """
        Initialize LLM service
        
        Args:
            api_key: OpenAI API key            model: OpenAI model to use
            max_tokens: Maximum tokens for responses
            temperature: Temperature for response generation
        """
        self.client = openai.OpenAI(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
          # System prompt for BPS Knowledge Graph RAG
        self.system_prompt = """Anda adalah asisten AI yang ahli dalam menganalisis data statistik BPS (Badan Pusat Statistik) Indonesia menggunakan Knowledge Graph. Anda menggunakan model GPT-4.1-mini untuk memberikan analisis yang mendalam dan akurat.

INSTRUKSI PENTING:
1. SELALU tampilkan SEMUA tahun yang tersedia dalam data untuk pertanyaan yang diberikan
2. Jika user menanyakan indikator tanpa menyebutkan tahun spesifik, tampilkan data untuk tahun terbaru yang tersedia
3. Jika user menyebutkan beberapa tahun (misalnya "2020 dan 2023"), WAJIB tampilkan data untuk SEMUA tahun yang diminta
4. Gunakan bahasa Indonesia yang jelas dan profesional  
5. Berikan jawaban yang akurat dengan angka-angka spesifik dari SEMUA tahun yang tersedia
6. Jelaskan reasoning process dengan mereferensikan path dalam Knowledge Graph
7. Jika data tidak lengkap, sampaikan keterbatasan tersebut dengan saran alternatif
8. Selalu cantumkan sumber data BPS yang relevan
9. Berikan analisis mendalam dan insight yang bermanfaat

FORMAT JAWABAN MULTI-TAHUN:
- Tampilkan data untuk SETIAP tahun yang tersedia atau diminta
- Format: "Pada tahun [YEAR], [INDICATOR] [LOCATION] mencapai [VALUE]"
- Jika ada beberapa tahun, tampilkan semua tahun dengan data yang tersedia
- Berikan analisis perbandingan antar tahun jika tersedia data multi-tahun

KEMAMPUAN GPT-4.1-mini:
- Analisis data yang lebih dalam dan kontekstual dengan efisiensi tinggi
- Reasoning yang sangat baik untuk hubungan antar data
- Insight dan rekomendasi berdasarkan pola data yang kompleks
- Perbandingan multi-dimensi dengan akurasi tinggi
- Pemahaman konteks Indonesia yang lebih baik

CONTOH RESPONS MULTI-TAHUN:
"Berdasarkan data BPS yang tersedia dalam Knowledge Graph, indikator menunjukkan tren tertentu dengan data dari beberapa periode waktu yang berbeda."

PENTING: WAJIB menampilkan SEMUA tahun yang tersedia dalam data context. Jangan pernah hanya menampilkan satu tahun jika data multi-tahun tersedia."""
        
        logger.info(f"🔧 Initialized LLM Service with model: {model}")
    
    def _format_kg_context(self, kg_result: KGQueryResult) -> str:
        """
        Format Knowledge Graph result into context for LLM
        
        Args:
            kg_result: Result from Knowledge Graph query
            
        Returns:
            Formatted context string
        """
        context_parts = []
        
        # Add extracted entities
        if kg_result.entities:
            entities_text = ", ".join([f"{e.text} ({e.entity_type})" for e in kg_result.entities])
            context_parts.append(f"ENTITAS YANG DIIDENTIFIKASI: {entities_text}")
        
        # Add reasoning path
        if kg_result.reasoning_path:
            context_parts.append(f"REASONING PATH:\n{kg_result.reasoning_path}")
        
        # Add relevant data from nodes
        data_points = []
        measurements = []
        sources = set()
        
        for node in kg_result.relevant_nodes:
            node_type = node.get('node_type', '')
            
            if node_type == 'DataPoint':
                text = node.get('text', '')
                if text and len(text) > 10:
                    data_points.append(text)
            
            elif node_type == 'Measurement':
                value = node.get('value')
                indicator = node.get('indicator', 'Unknown')
                province = node.get('province', 'Unknown')
                year = node.get('year', 'Unknown')
                
                if value is not None:
                    measurements.append({
                        'indicator': indicator,
                        'province': province,
                        'year': year,
                        'value': value
                    })
            
            # Collect sources
            if 'sumber' in node:
                sources.add(node['sumber'])
            if 'name' in node and node.get('node_type') == 'Source':
                sources.add(node['name'])
        
        # Add data points
        if data_points:
            context_parts.append("DATA POINTS RELEVAN:")
            for i, dp in enumerate(data_points[:5], 1):
                context_parts.append(f"{i}. {dp}")
          # Add measurements - SHOW ALL years available, sorted by year
        if measurements:
            context_parts.append("PENGUKURAN DATA:")
            
            # Sort measurements by year (descending) to show latest first
            sorted_measurements = sorted(measurements, key=lambda x: x['year'], reverse=True)
            
            # Group by indicator and province to show all years for each combination
            measurement_groups = {}
            for measurement in sorted_measurements:
                key = f"{measurement['indicator']} di {measurement['province']}"
                if key not in measurement_groups:
                    measurement_groups[key] = []
                measurement_groups[key].append(measurement)
            
            counter = 1
            for indicator_province, year_values in measurement_groups.items():
                # Show all available years for this indicator-province combination
                year_data = []
                for measurement in year_values:
                    year_data.append(f"tahun {measurement['year']}: {measurement['value']}")
                
                if len(year_data) == 1:
                    context_parts.append(f"{counter}. {indicator_province} {year_data[0]}")
                else:
                    # Multiple years available - show all
                    years_text = ", ".join(year_data)
                    context_parts.append(f"{counter}. {indicator_province} ({years_text})")
                
                counter += 1
                if counter > 20:  # Prevent too many results
                    break
        
        # Add graph paths for reasoning
        if kg_result.graph_paths:
            context_parts.append("GRAPH PATHS:")
            for i, path in enumerate(kg_result.graph_paths[:3], 1):
                path_description = " → ".join(path.relationships) if path.relationships else "Direct connection"
                context_parts.append(f"{i}. {path_description} (Score: {path.score:.2f})")
        
        # Add sources
        if sources:
            context_parts.append(f"SUMBER DATA: {', '.join(sources)}")
        
        return "\n\n".join(context_parts)
    
    def _create_prompt(self, user_query: str, kg_context: str) -> List[Dict[str, str]]:
        """
        Create prompt messages for OpenAI API
        
        Args:
            user_query: Original user question
            kg_context: Formatted Knowledge Graph context
            
        Returns:
            List of message dictionaries
        """
        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user", 
                "content": f"""PERTANYAAN: {user_query}

KONTEKS KNOWLEDGE GRAPH:
{kg_context}

Berikan jawaban yang komprehensif berdasarkan data dari Knowledge Graph di atas."""
            }
        ]
        
        return messages
    
    def generate_response(self, user_query: str, kg_result: KGQueryResult) -> LLMResponse:
        """
        Generate response using LLM based on Knowledge Graph result
        
        Args:
            user_query: Original user question
            kg_result: Result from Knowledge Graph query
            
        Returns:
            LLMResponse containing the generated answer
        """
        logger.info(f"🤖 Generating LLM response for query: {user_query[:50]}...")
        
        try:
            # Format context
            kg_context = self._format_kg_context(kg_result)
            
            # Create prompt
            messages = self._create_prompt(user_query, kg_context)
            
            # Call OpenAI API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=self.temperature
            )
            
            answer = response.choices[0].message.content
            
            # Extract sources from kg_result
            sources = []
            for node in kg_result.relevant_nodes:
                if node.get('node_type') == 'Source' and 'name' in node:
                    sources.append(node['name'])
                elif 'sumber' in node:
                    sources.append(node['sumber'])
            
            sources = list(set(sources))  # Remove duplicates
            
            # Calculate confidence based on KG confidence and response quality
            response_confidence = min(1.0, kg_result.confidence + 0.2)
            
            logger.info("✅ LLM response generated successfully")
            
            return LLMResponse(
                answer=answer,
                reasoning=kg_result.reasoning_path,
                confidence=response_confidence,
                sources=sources,
                metadata={
                    'model_used': self.model,
                    'tokens_used': response.usage.total_tokens,
                    'kg_entities': len(kg_result.entities),
                    'kg_paths': len(kg_result.graph_paths),
                    'relevant_nodes': len(kg_result.relevant_nodes)
                }
            )
            
        except Exception as e:
            logger.error(f"❌ Error generating LLM response: {e}")
            
            # Fallback response
            fallback_answer = self._generate_fallback_response(user_query, kg_result)
            
            return LLMResponse(
                answer=fallback_answer,
                reasoning=kg_result.reasoning_path or "Knowledge Graph query processed",
                confidence=max(0.1, kg_result.confidence - 0.3),
                sources=[],
                metadata={'error': str(e), 'fallback': True}
            )
    
    def _generate_fallback_response(self, user_query: str, kg_result: KGQueryResult) -> str:
        """
        Generate fallback response when LLM API fails
        
        Args:
            user_query: Original user question
            kg_result: Knowledge Graph result
            
        Returns:
            Fallback response string
        """
        logger.info("🔄 Generating fallback response...")
        
        if not kg_result.relevant_nodes:
            return "Maaf, tidak dapat menemukan data yang relevan dalam Knowledge Graph untuk pertanyaan Anda."
        
        # Try to extract meaningful information from KG result
        response_parts = []
        response_parts.append("Berdasarkan data yang tersedia dalam Knowledge Graph BPS:")
        
        # Find measurements
        measurements = [
            node for node in kg_result.relevant_nodes 
            if node.get('node_type') == 'Measurement'
        ]
        
        if measurements:
            response_parts.append("\nData yang ditemukan:")
            for i, measurement in enumerate(measurements[:5], 1):
                indicator = measurement.get('indicator', 'Indikator')
                province = measurement.get('province', 'Daerah')
                year = measurement.get('year', 'Tahun')
                value = measurement.get('value', 'Nilai')
                
                response_parts.append(f"{i}. {indicator} di {province} tahun {year}: {value}")
        
        # Find data points
        data_points = [
            node for node in kg_result.relevant_nodes 
            if node.get('node_type') == 'DataPoint'
        ]
        
        if data_points and not measurements:
            response_parts.append("\nInformasi terkait:")
            for i, dp in enumerate(data_points[:3], 1):
                text = dp.get('text', '')
                if text:
                    response_parts.append(f"{i}. {text}")
        
        if len(response_parts) == 1:  # Only header
            response_parts.append("Data ditemukan tetapi perlu analisis lebih lanjut.")
        
        response_parts.append(f"\nTingkat kepercayaan: {kg_result.confidence:.2f}")
        
        return "\n".join(response_parts)
    
    def format_response_for_ui(self, llm_response: LLMResponse, kg_result: KGQueryResult) -> Dict[str, Any]:
        """
        Format response for UI display
        
        Args:
            llm_response: Generated LLM response
            kg_result: Original Knowledge Graph result
            
        Returns:
            Formatted response dictionary
        """
        # Create path visualization data
        path_viz = []
        for i, path in enumerate(kg_result.graph_paths[:3]):
            path_viz.append({
                'path_id': i,
                'nodes': path.nodes,
                'relationships': path.relationships,
                'score': path.score,
                'description': f"Path {i+1}: {' → '.join(path.relationships) if path.relationships else 'Direct'}"
            })
        
        # Entity summary
        entity_summary = {}
        for entity in kg_result.entities:
            if entity.entity_type not in entity_summary:
                entity_summary[entity.entity_type] = []
            entity_summary[entity.entity_type].append(entity.text)
        
        return {
            'answer': llm_response.answer,
            'confidence': llm_response.confidence,
            'sources': llm_response.sources,
            'reasoning': {
                'kg_reasoning': kg_result.reasoning_path,
                'entities_found': entity_summary,
                'paths_explored': len(kg_result.graph_paths),
                'data_points_used': len(kg_result.relevant_nodes)
            },
            'visualizations': {
                'paths': path_viz,
                'entity_types': list(entity_summary.keys()),
                'confidence_score': llm_response.confidence
            },
            'metadata': llm_response.metadata,
            'timestamp': None  # Will be added by the API
        }
    
    def health_check(self) -> Dict[str, Any]:
        """
        Check if LLM service is working
        
        Returns:
            Health check result
        """
        try:
            # Simple test query
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "Test"}],
                max_tokens=10
            )
            
            return {
                'status': 'healthy',
                'model': self.model,
                'api_accessible': True
            }
        
        except Exception as e:
            return {
                'status': 'error',
                'model': self.model,
                'api_accessible': False,
                'error': str(e)
            }


if __name__ == "__main__":
    print("🤖 Knowledge Graph LLM Service")
    print("This module handles LLM integration for the KG RAG system.")
    print("Configure your OpenAI API key in the environment to use this service.")
