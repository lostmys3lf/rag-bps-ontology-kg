"""
Knowledge Graph Query module for entity extraction and graph-based retrieval
Handles question understanding, entity extraction, and graph traversal
"""

import re
import networkx as nx
from typing import Dict, List, Set, Tuple, Any, Optional
from dataclasses import dataclass
import logging
from collections import defaultdict
import json

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class QueryEntity:
    """Represents an extracted entity from user query"""
    text: str
    entity_type: str
    confidence: float
    normalized: str = None


@dataclass
class GraphPath:
    """Represents a path in the knowledge graph"""
    nodes: List[str]
    relationships: List[str]
    score: float
    context: Dict[str, Any]


@dataclass
class KGQueryResult:
    """Result of knowledge graph query"""
    entities: List[QueryEntity]
    graph_paths: List[GraphPath]
    relevant_nodes: List[Dict]
    reasoning_path: str
    confidence: float


class BPSEntityExtractor:
    """
    Entity extractor specifically designed for BPS Indonesia queries
    """
    
    def __init__(self):
        """Initialize entity extractor with BPS-specific patterns"""
        
        # Indonesian provinces
        self.provinces = {
            'aceh', 'sumatera utara', 'sumatera barat', 'riau', 'jambi', 
            'sumatera selatan', 'bengkulu', 'lampung', 'kepulauan bangka belitung',
            'kepulauan riau', 'dki jakarta', 'jawa barat', 'jawa tengah', 
            'di yogyakarta', 'jawa timur', 'banten', 'bali', 'nusa tenggara barat',
            'nusa tenggara timur', 'kalimantan barat', 'kalimantan tengah',
            'kalimantan selatan', 'kalimantan timur', 'kalimantan utara',
            'sulawesi utara', 'sulawesi tengah', 'sulawesi selatan',
            'sulawesi tenggara', 'gorontalo', 'sulawesi barat', 'maluku',
            'maluku utara', 'papua barat', 'papua'
        }
          # BPS indicators/themes
        self.indicators = {
            'ipm': ['indeks pembangunan manusia', 'ipm', 'human development index'],
            'kemiskinan': ['kemiskinan', 'penduduk miskin', 'poverty', 'miskin', 'termiskin'],
            'pengangguran': ['pengangguran', 'unemployment', 'tpt', 'tingkat pengangguran terbuka'],
            'inflasi': ['inflasi', 'inflation'],
            'pertumbuhan ekonomi': ['pertumbuhan ekonomi', 'economic growth', 'gdp'],
            'neraca perdagangan': ['neraca perdagangan', 'trade balance', 'ekspor', 'impor'],
            'e-commerce': ['e-commerce', 'perdagangan elektronik'],
            'pendidikan digital': ['pendidikan digital', 'digital education'],
            'kesejahteraan sosial': ['kesejahteraan sosial', 'social welfare'],
            'penduduk usia produktif': ['penduduk usia produktif', 'working age population'],
            'penduduk': ['penduduk', 'populasi', 'jumlah penduduk', 'demographic', 'demografi']
        }
        
        # Year patterns - fix regex to capture full year
        self.year_pattern = r'\b(?:19|20)\d{2}\b'
        
        # Value patterns
        self.value_patterns = [
            r'\b\d+[.,]\d+\b',  # Decimal numbers
            r'\b\d+\s*persen\b',  # Percentages
            r'\b\d+\s*%\b'  # Percentage symbol
        ]
        
        logger.info("🔧 Initialized BPS Entity Extractor")
    
    def extract_entities(self, query: str) -> List[QueryEntity]:
        """
        Extract entities from user query with improved flexibility
        
        Args:
            query: User query text
            
        Returns:
            List of extracted entities
        """
        entities = []
        query_lower = query.lower()
        
        # Extract provinces with flexible matching
        for province in self.provinces:
            # Check for exact match
            if province in query_lower:
                entities.append(QueryEntity(
                    text=province,
                    entity_type='province',
                    confidence=0.9,
                    normalized=province
                ))
            # Check for partial matches (for multi-word provinces)
            elif len(province.split()) > 1:
                # For multi-word provinces like "jawa barat", check if all words appear
                province_words = province.split()
                if all(word in query_lower for word in province_words):
                    entities.append(QueryEntity(
                        text=province,
                        entity_type='province',
                        confidence=0.85,
                        normalized=province
                    ))
        
        # Remove duplicate provinces (keep highest confidence)
        seen_provinces = {}
        for entity in entities:
            if entity.entity_type == 'province':
                if entity.text not in seen_provinces or entity.confidence > seen_provinces[entity.text].confidence:
                    seen_provinces[entity.text] = entity
        
        # Rebuild entities list without province duplicates
        entities = [e for e in entities if e.entity_type != 'province'] + list(seen_provinces.values())
        
        # Extract indicators/themes
        for theme, keywords in self.indicators.items():
            for keyword in keywords:
                if keyword in query_lower:
                    entities.append(QueryEntity(
                        text=keyword,
                        entity_type='theme',
                        confidence=0.8,
                        normalized=theme
                    ))
                    break  # Only add once per theme
        
        # Extract years
        years = re.findall(self.year_pattern, query)
        for year in years:
            entities.append(QueryEntity(
                text=year,
                entity_type='year',
                confidence=0.95,
                normalized=int(year)
            ))
        
        # Extract values
        for pattern in self.value_patterns:
            values = re.findall(pattern, query)
            for value in values:
                entities.append(QueryEntity(
                    text=value,
                    entity_type='value',
                    confidence=0.7,
                    normalized=value
                ))
        
        # Extract comparison keywords
        comparison_patterns = {
            'tertinggi': 'highest',
            'terendah': 'lowest',
            'terbesar': 'largest',
            'terkecil': 'smallest',
            'naik': 'increase',
            'turun': 'decrease',
            'meningkat': 'increase',
            'menurun': 'decrease',
            'bandingkan': 'compare',
            'perbandingan': 'comparison'
        }
        
        for pattern, normalized in comparison_patterns.items():
            if pattern in query_lower:
                entities.append(QueryEntity(
                    text=pattern,
                    entity_type='comparison',
                    confidence=0.8,
                    normalized=normalized
                ))
        
        logger.info(f"🔍 Extracted {len(entities)} entities from query")
        return entities


class KnowledgeGraphQuery:
    """
    Knowledge Graph query engine for BPS data
    """
    
    def __init__(self, graph: nx.MultiDiGraph):
        """
        Initialize KG query engine
        
        Args:
            graph: NetworkX graph containing BPS knowledge graph
        """
        self.graph = graph
        self.entity_extractor = BPSEntityExtractor()
        
        # Build lookup indexes for faster querying
        self._build_indexes()
        
        logger.info(f"🔧 Initialized KG Query Engine with {self.graph.number_of_nodes()} nodes")
    
    def _build_indexes(self):
        """Build indexes for faster entity lookup"""
        self.node_by_type = defaultdict(list)
        self.node_by_label = {}
        self.node_by_property = defaultdict(lambda: defaultdict(list))
        
        for node_id, node_data in self.graph.nodes(data=True):
            node_type = node_data.get('node_type', 'Unknown')
            label = node_data.get('label', '')
            
            self.node_by_type[node_type].append(node_id)
            self.node_by_label[label.lower()] = node_id
            
            # Index by properties
            for prop_key, prop_value in node_data.items():
                if prop_key not in ['label', 'node_type']:
                    if isinstance(prop_value, (str, int, float)):
                        self.node_by_property[prop_key][str(prop_value).lower()].append(node_id)
        
        logger.info("📇 Built node indexes for faster lookup")
    
    def find_nodes_by_entity(self, entity: QueryEntity) -> List[str]:
        """
        Find graph nodes matching an extracted entity
        
        Args:
            entity: Extracted entity
            
        Returns:
            List of matching node IDs
        """
        matching_nodes = []
        
        if entity.entity_type == 'province':
            # Look for province nodes
            province_nodes = self.node_by_type.get('Province', [])
            for node_id in province_nodes:
                node_data = self.graph.nodes[node_id]
                if entity.normalized.lower() in node_data.get('name', '').lower():
                    matching_nodes.append(node_id)
        
        elif entity.entity_type == 'theme':
            # Look for theme nodes
            theme_nodes = self.node_by_type.get('Theme', [])
            for node_id in theme_nodes:
                node_data = self.graph.nodes[node_id]
                if entity.normalized.lower() in node_data.get('name', '').lower():
                    matching_nodes.append(node_id)
        
        elif entity.entity_type == 'year':
            # Look for year nodes
            year_nodes = self.node_by_type.get('Year', [])
            for node_id in year_nodes:
                node_data = self.graph.nodes[node_id]
                if node_data.get('year') == entity.normalized:
                    matching_nodes.append(node_id)
        
        return matching_nodes
    
    def find_graph_paths(self, start_nodes: List[str], target_nodes: List[str], 
                        max_depth: int = 3) -> List[GraphPath]:
        """
        Find paths between start and target nodes in the graph
        
        Args:
            start_nodes: Starting node IDs
            target_nodes: Target node IDs
            max_depth: Maximum path depth
            
        Returns:
            List of graph paths
        """
        paths = []
        
        for start in start_nodes:
            for target in target_nodes:
                if start == target:
                    # Same node
                    paths.append(GraphPath(
                        nodes=[start],
                        relationships=[],
                        score=1.0,
                        context={'type': 'direct_match'}
                    ))
                    continue
                
                try:
                    # Find shortest path
                    if nx.has_path(self.graph, start, target):
                        path = nx.shortest_path(self.graph, start, target)
                        if len(path) <= max_depth + 1:
                            # Get relationships in path
                            relationships = []
                            for i in range(len(path) - 1):
                                edge_data = self.graph.get_edge_data(path[i], path[i+1])
                                if edge_data:
                                    rel_type = list(edge_data.values())[0].get('relationship_type', 'CONNECTED')
                                    relationships.append(rel_type)
                            
                            score = max(0.1, 1.0 - (len(path) - 2) * 0.2)  # Decay score with distance
                            
                            paths.append(GraphPath(
                                nodes=path,
                                relationships=relationships,
                                score=score,
                                context={'type': 'path', 'length': len(path)}
                            ))
                
                except nx.NetworkXNoPath:
                    continue
        
        # Sort by score
        paths.sort(key=lambda x: x.score, reverse=True)
        return paths
    
    def get_neighboring_context(self, node_ids: List[str], depth: int = 1) -> List[Dict]:
        """
        Get neighboring nodes as context
        
        Args:
            node_ids: Central node IDs
            depth: Neighborhood depth
            
        Returns:
            List of neighboring node data
        """
        context_nodes = []
        visited = set(node_ids)
        
        for node_id in node_ids:
            # Get direct neighbors
            neighbors = list(self.graph.neighbors(node_id))
            predecessors = list(self.graph.predecessors(node_id))
            
            all_neighbors = set(neighbors + predecessors) - visited
            
            for neighbor in all_neighbors:
                neighbor_data = self.graph.nodes[neighbor].copy()
                neighbor_data['node_id'] = neighbor
                
                # Add relationship context
                edge_data = self.graph.get_edge_data(node_id, neighbor) or self.graph.get_edge_data(neighbor, node_id)
                if edge_data:
                    neighbor_data['relationship'] = list(edge_data.values())[0].get('relationship_type', 'CONNECTED')
                
                context_nodes.append(neighbor_data)
                visited.add(neighbor)
        
        return context_nodes

    def query_graph(self, query: str, max_results: int = 10) -> KGQueryResult:
        """
        Main query function - extract entities and query the knowledge graph
        
        Args:
            query: User query string
            max_results: Maximum number of results to return
            
        Returns:
            KGQueryResult containing entities, paths, and context
        """
        logger.info(f"🔍 Processing query: {query}")
        
        # Extract entities
        entities = self.entity_extractor.extract_entities(query)
        
        # Handle case where no year is specified - add latest year logic
        has_year = any(e.entity_type == 'year' for e in entities)
        has_province_or_theme = any(e.entity_type in ['province', 'theme'] for e in entities)
        
        if not has_year and has_province_or_theme:
            logger.info("🔍 No specific year found, will query for latest available year")
        
        if not entities:
            logger.warning("⚠️  No entities extracted from query")
            return KGQueryResult(
                entities=[],
                graph_paths=[],
                relevant_nodes=[],
                reasoning_path="No entities could be extracted from the query.",
                confidence=0.0
            )
          # Find matching nodes for each entity
        entity_nodes = defaultdict(list)
        for entity in entities:
            matching_nodes = self.find_nodes_by_entity(entity)
            entity_nodes[entity.entity_type].extend(matching_nodes)

        # Handle no specific year case - add latest year
        if not has_year and has_province_or_theme:
            latest_year = self._find_latest_year_for_entities(entity_nodes)
            if latest_year:
                # Add latest year entity
                latest_year_entity = QueryEntity(
                    text=str(latest_year),
                    entity_type='year',
                    confidence=0.8,
                    normalized=latest_year
                )
                entities.append(latest_year_entity)
                
                # Find year nodes for latest year
                year_nodes = self.node_by_type.get('Year', [])
                for node_id in year_nodes:
                    node_data = self.graph.nodes[node_id]
                    if node_data.get('year') == latest_year:
                        entity_nodes['year'].append(node_id)
                
                reasoning_steps = [f"📝 Extracted entities: {[e.text for e in entities]} (latest year {latest_year} added automatically)"]
            else:
                reasoning_steps = [f"📝 Extracted entities: {[e.text for e in entities]}"]
        else:
            reasoning_steps = [f"📝 Extracted entities: {[e.text for e in entities]}"]

        # Find paths between different entity types
        all_paths = []
        
        # Province-Theme paths
        if 'province' in entity_nodes and 'theme' in entity_nodes:
            paths = self.find_graph_paths(entity_nodes['province'], entity_nodes['theme'])
            all_paths.extend(paths)
            reasoning_steps.append(f"🔗 Found {len(paths)} paths between provinces and themes")
        
        # Province-Year paths (handle multiple years)
        if 'province' in entity_nodes and 'year' in entity_nodes:
            # Get all year entities to handle multiple years
            year_entities = [e for e in entities if e.entity_type == 'year']
            for year_entity in year_entities:
                year_specific_nodes = []
                for node_id in entity_nodes['year']:
                    node_data = self.graph.nodes[node_id]
                    if node_data.get('year') == year_entity.normalized:
                        year_specific_nodes.append(node_id)
                
                if year_specific_nodes:
                    paths = self.find_graph_paths(entity_nodes['province'], year_specific_nodes)
                    all_paths.extend(paths)
                    reasoning_steps.append(f"📅 Found {len(paths)} paths between provinces and year {year_entity.text}")
        
        # Theme-Year paths (handle multiple years)
        if 'theme' in entity_nodes and 'year' in entity_nodes:
            year_entities = [e for e in entities if e.entity_type == 'year']
            for year_entity in year_entities:
                year_specific_nodes = []
                for node_id in entity_nodes['year']:
                    node_data = self.graph.nodes[node_id]
                    if node_data.get('year') == year_entity.normalized:
                        year_specific_nodes.append(node_id)
                
                if year_specific_nodes:
                    paths = self.find_graph_paths(entity_nodes['theme'], year_specific_nodes)
                    all_paths.extend(paths)
                    reasoning_steps.append(f"🎯 Found {len(paths)} paths between themes and year {year_entity.text}")

        # Get relevant nodes from paths - ensure all years are represented
        relevant_nodes = []
        seen_nodes = set()
        
        for path in all_paths[:max_results * 2]:  # Increase to capture more years
            for node_id in path.nodes:
                if node_id not in seen_nodes:
                    node_data = self.graph.nodes[node_id].copy()
                    node_data['node_id'] = node_id
                    relevant_nodes.append(node_data)
                    seen_nodes.add(node_id)
        
        # Add neighboring context
        if relevant_nodes:
            central_nodes = [node['node_id'] for node in relevant_nodes[:5]]
            context_nodes = self.get_neighboring_context(central_nodes)
            relevant_nodes.extend(context_nodes)
        
        # Handle comparison queries
        if any(e.entity_type == 'comparison' for e in entities):
            reasoning_steps.append("🔄 Processing comparison query...")
            relevant_nodes = self._handle_comparison_query(entities, relevant_nodes)
        
        # Calculate confidence
        confidence = min(1.0, len(relevant_nodes) * 0.1 + len(all_paths) * 0.2)
        
        reasoning_path = "\n".join(reasoning_steps)
        
        logger.info(f"✅ Query processed: {len(all_paths)} paths, {len(relevant_nodes)} nodes")
        
        return KGQueryResult(
            entities=entities,
            graph_paths=all_paths[:max_results],
            relevant_nodes=relevant_nodes[:max_results * 2],
            reasoning_path=reasoning_path,
            confidence=confidence
        )
    
    def _handle_comparison_query(self, entities: List[QueryEntity], nodes: List[Dict]) -> List[Dict]:
        """
        Handle comparison queries (highest, lowest, etc.)
        
        Args:
            entities: Extracted entities
            nodes: Current relevant nodes
            
        Returns:
            Filtered and sorted nodes for comparison
        """
        comparison_entities = [e for e in entities if e.entity_type == 'comparison']
        
        if not comparison_entities:
            return nodes
        
        comparison_type = comparison_entities[0].normalized
        
        # Filter for measurement nodes
        measurement_nodes = [n for n in nodes if n.get('node_type') == 'Measurement']
        
        if not measurement_nodes:
            return nodes
        
        # Sort based on comparison type
        if comparison_type in ['highest', 'largest']:
            measurement_nodes.sort(key=lambda x: x.get('value', 0), reverse=True)
        elif comparison_type in ['lowest', 'smallest']:
            measurement_nodes.sort(key=lambda x: x.get('value', 0))
        
        # Return top measurements plus original nodes
        return measurement_nodes[:5] + [n for n in nodes if n.get('node_type') != 'Measurement']
    
    def explain_reasoning(self, query_result: KGQueryResult) -> str:
        """
        Generate human-readable explanation of the reasoning process
        
        Args:
            query_result: Result from query_graph
            
        Returns:
            Human-readable explanation
        """
        explanation = []
        
        explanation.append("🧠 **Reasoning Process:**")
        explanation.append(f"1. **Entity Extraction**: Found {len(query_result.entities)} entities")
        
        for entity in query_result.entities:
            explanation.append(f"   - {entity.text} ({entity.entity_type})")
        
        explanation.append(f"2. **Graph Traversal**: Discovered {len(query_result.graph_paths)} relevant paths")
        
        for i, path in enumerate(query_result.graph_paths[:3]):
            path_desc = " → ".join([
                f"{self.graph.nodes[node]['label']}" for node in path.nodes
            ])
            explanation.append(f"   - Path {i+1}: {path_desc}")
        
        explanation.append(f"3. **Context Gathering**: Retrieved {len(query_result.relevant_nodes)} relevant data points")
        
        explanation.append(f"4. **Confidence Score**: {query_result.confidence:.2f}")
        
        return "\n".join(explanation)
    
    def _find_latest_year_for_entities(self, entity_nodes: Dict) -> Optional[int]:
        """
        Find the latest available year for the given province/theme entities
        
        Args:
            entity_nodes: Dictionary of entity types and their matching nodes
            
        Returns:
            Latest year as integer, or None if not found
        """
        latest_year = None
        
        # Look through measurement nodes to find the latest year
        for node_id, node_data in self.graph.nodes(data=True):
            if node_data.get('node_type') == 'Measurement':
                year = node_data.get('year')
                if year and isinstance(year, (int, str)):
                    try:
                        year_int = int(year)
                        if latest_year is None or year_int > latest_year:
                            latest_year = year_int
                    except (ValueError, TypeError):
                        continue
        
        return latest_year

    def _get_all_years_for_entities(self, entity_nodes: Dict) -> List[int]:
        """
        Find all available years for the given province/theme entities
        
        Args:
            entity_nodes: Dictionary of entity types and their matching nodes
            
        Returns:
            List of available years sorted in descending order
        """
        years = set()
        
        # Look through measurement nodes to find all years
        for node_id, node_data in self.graph.nodes(data=True):
            if node_data.get('node_type') == 'Measurement':
                year = node_data.get('year')
                if year and isinstance(year, (int, str)):
                    try:
                        year_int = int(year)
                        years.add(year_int)
                    except (ValueError, TypeError):
                        continue
        
        return sorted(list(years), reverse=True)

if __name__ == "__main__":
    # Example usage (requires running ETL first)
    print("🔧 Knowledge Graph Query Engine")
    print("This module requires a built knowledge graph to function.")
    print("Run kg_etl.py first to build the graph, then use this module for querying.")
