"""
ETL (Extract, Transform, Load) script for building Knowledge Graph from BPS data
Converts JSON data into Neo4j/NetworkX graph structure with nodes and relationships
"""

import json
import networkx as nx
import pandas as pd
from typing import Dict, List, Set, Tuple, Any
from dataclasses import dataclass
import re
from collections import defaultdict
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class KGNode:
    """Represents a node in the Knowledge Graph"""
    id: str
    label: str
    node_type: str
    properties: Dict[str, Any]


@dataclass
class KGRelationship:
    """Represents a relationship in the Knowledge Graph"""
    source: str
    target: str
    relationship_type: str
    properties: Dict[str, Any] = None


class BPSKnowledgeGraphETL:
    """
    ETL pipeline for transforming BPS data into Knowledge Graph structure
    """
    
    def __init__(self, data_path: str):
        """
        Initialize ETL pipeline
        
        Args:
            data_path: Path to BPS JSON metadata file
        """
        self.data_path = data_path
        self.nodes: List[KGNode] = []
        self.relationships: List[KGRelationship] = []
        self.graph = nx.MultiDiGraph()
        
        # Entity collections for deduplication
        self.provinces: Set[str] = set()
        self.themes: Set[str] = set()
        self.years: Set[int] = set()
        self.indicators: Set[str] = set()
        self.sources: Set[str] = set()
        
        logger.info(f"Initialized ETL pipeline for data: {data_path}")
    
    def extract_data(self) -> List[Dict]:
        """
        Extract data from JSON file
        
        Returns:
            List of data entries
        """
        logger.info("🔄 Extracting data from JSON file...")
        
        try:
            with open(self.data_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            logger.info(f"✅ Successfully extracted {len(data)} entries")
            return data
            
        except Exception as e:
            logger.error(f"❌ Failed to extract data: {e}")
            raise
    
    def extract_entities_from_text(self, text: str) -> Dict[str, List[str]]:
        """
        Extract entities from text using rule-based approach
        
        Args:
            text: Text to extract entities from
            
        Returns:
            Dictionary of extracted entities by type
        """
        entities = {
            'provinces': [],
            'indicators': [],
            'values': [],
            'years': []
        }
        
        # Extract provinces (pattern: "di [Province] pada tahun")
        province_pattern = r'di\s+([A-Za-z\s]+?)\s+pada\s+tahun'
        province_matches = re.findall(province_pattern, text, re.IGNORECASE)
        entities['provinces'].extend([p.strip() for p in province_matches])
        
        # Extract indicators from common patterns
        indicator_patterns = [
            r'(Indeks Pembangunan Manusia)',
            r'(Tingkat Pengangguran)',
            r'(Persentase Penduduk Miskin)',
            r'(Inflasi)',
            r'(Pertumbuhan Ekonomi)',
            r'(Neraca Perdagangan)',
        ]
        
        for pattern in indicator_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities['indicators'].extend(matches)
        
        # Extract numeric values
        value_pattern = r'sebesar\s+([\d,\.]+)'
        value_matches = re.findall(value_pattern, text, re.IGNORECASE)
        entities['values'].extend(value_matches)
        
        # Extract years
        year_pattern = r'tahun\s+(\d{4})'
        year_matches = re.findall(year_pattern, text)
        entities['years'].extend([int(y) for y in year_matches])
        
        return entities
    
    def create_node_id(self, node_type: str, identifier: str) -> str:
        """
        Create a unique node ID
        
        Args:
            node_type: Type of the node
            identifier: Unique identifier for the node
            
        Returns:
            Unique node ID
        """
        # Clean identifier for use in ID
        clean_id = re.sub(r'[^\w\s-]', '', str(identifier)).strip()
        clean_id = re.sub(r'\s+', '_', clean_id).lower()
        
        return f"{node_type}:{clean_id}"
    
    def transform_data(self, data: List[Dict]) -> Tuple[List[KGNode], List[KGRelationship]]:
        """
        Transform raw data into nodes and relationships
        
        Args:
            data: Raw data entries
            
        Returns:
            Tuple of (nodes, relationships)
        """
        logger.info("🔄 Transforming data into knowledge graph structure...")
        
        nodes = []
        relationships = []
        
        # Track entity counts for statistics
        entity_stats = defaultdict(int)
        
        for i, entry in enumerate(data):
            text = entry.get('text', '')
            metadata = entry.get('metadata', {})
            
            # Extract entities from text
            text_entities = self.extract_entities_from_text(text)
            
            # Create data point node
            data_id = self.create_node_id('data_point', f"entry_{i}")
            data_node = KGNode(
                id=data_id,
                label=text[:100] + "..." if len(text) > 100 else text,
                node_type='DataPoint',
                properties={
                    'text': text,
                    'full_text': text,
                    'entry_index': i
                }
            )
            nodes.append(data_node)
            entity_stats['DataPoint'] += 1
            
            # Province node
            province = metadata.get('province')
            if province:
                self.provinces.add(province)
                province_id = self.create_node_id('province', province)
                province_node = KGNode(
                    id=province_id,
                    label=province,
                    node_type='Province',
                    properties={'name': province, 'type': 'administrative_division'}
                )
                nodes.append(province_node)
                entity_stats['Province'] += 1
                
                # Relationship: DataPoint -> LOCATED_IN -> Province
                relationships.append(KGRelationship(
                    source=data_id,
                    target=province_id,
                    relationship_type='LOCATED_IN',
                    properties={'extracted_from': 'metadata'}
                ))
            
            # Theme/Indicator node
            tema = metadata.get('tema')
            if tema:
                self.themes.add(tema)
                tema_id = self.create_node_id('theme', tema)
                tema_node = KGNode(
                    id=tema_id,
                    label=tema.title(),
                    node_type='Theme',
                    properties={'name': tema, 'type': 'indicator_category'}
                )
                nodes.append(tema_node)
                entity_stats['Theme'] += 1
                
                # Relationship: DataPoint -> BELONGS_TO -> Theme
                relationships.append(KGRelationship(
                    source=data_id,
                    target=tema_id,
                    relationship_type='BELONGS_TO',
                    properties={'extracted_from': 'metadata'}
                ))
            
            # Year node
            tahun = metadata.get('tahun')
            if tahun:
                self.years.add(tahun)
                year_id = self.create_node_id('year', str(tahun))
                year_node = KGNode(
                    id=year_id,
                    label=str(tahun),
                    node_type='Year',
                    properties={'year': tahun, 'type': 'temporal'}
                )
                nodes.append(year_node)
                entity_stats['Year'] += 1
                
                # Relationship: DataPoint -> OCCURRED_IN -> Year
                relationships.append(KGRelationship(
                    source=data_id,
                    target=year_id,
                    relationship_type='OCCURRED_IN',
                    properties={'extracted_from': 'metadata'}
                ))
            
            # Value/Measurement node
            value = metadata.get('value')
            if value is not None:
                value_id = self.create_node_id('measurement', f"{tema}_{province}_{tahun}_{value}")
                value_node = KGNode(
                    id=value_id,
                    label=f"{value}",
                    node_type='Measurement',
                    properties={
                        'value': value,
                        'indicator': tema,
                        'province': province,
                        'year': tahun,
                        'type': 'quantitative_measure'
                    }
                )
                nodes.append(value_node)
                entity_stats['Measurement'] += 1
                
                # Relationship: DataPoint -> HAS_VALUE -> Measurement
                relationships.append(KGRelationship(
                    source=data_id,
                    target=value_id,
                    relationship_type='HAS_VALUE',
                    properties={'value': value, 'extracted_from': 'metadata'}
                ))
            
            # Source node
            sumber = metadata.get('sumber')
            if sumber:
                self.sources.add(sumber)
                source_id = self.create_node_id('source', sumber)
                source_node = KGNode(
                    id=source_id,
                    label=sumber,
                    node_type='Source',
                    properties={'name': sumber, 'type': 'data_source'}
                )
                nodes.append(source_node)
                entity_stats['Source'] += 1
                
                # Relationship: DataPoint -> SOURCED_FROM -> Source
                relationships.append(KGRelationship(
                    source=data_id,
                    target=source_id,
                    relationship_type='SOURCED_FROM',
                    properties={'extracted_from': 'metadata'}
                ))
        
        # Create cross-entity relationships for better connectivity
        self._create_cross_relationships(nodes, relationships)
        
        # Remove duplicates
        unique_nodes = self._deduplicate_nodes(nodes)
        unique_relationships = self._deduplicate_relationships(relationships)
        
        # Log statistics
        logger.info("📊 Entity extraction statistics:")
        for entity_type, count in entity_stats.items():
            logger.info(f"   {entity_type}: {count}")
        
        logger.info(f"✅ Transformed data into {len(unique_nodes)} nodes and {len(unique_relationships)} relationships")
        
        self.nodes = unique_nodes
        self.relationships = unique_relationships
        
        return unique_nodes, unique_relationships
    
    def _create_cross_relationships(self, nodes: List[KGNode], relationships: List[KGRelationship]):
        """Create additional relationships between entities for better graph connectivity"""
        
        # Group nodes by type
        nodes_by_type = defaultdict(list)
        for node in nodes:
            nodes_by_type[node.node_type].append(node)
        
        # Create Province -> Year relationships (when they appear together)
        province_year_pairs = set()
        measurement_nodes = nodes_by_type.get('Measurement', [])
        
        for measurement in measurement_nodes:
            props = measurement.properties
            province = props.get('province')
            year = props.get('year')
            
            if province and year:
                province_id = self.create_node_id('province', province)
                year_id = self.create_node_id('year', str(year))
                pair = (province_id, year_id)
                
                if pair not in province_year_pairs:
                    province_year_pairs.add(pair)
                    relationships.append(KGRelationship(
                        source=province_id,
                        target=year_id,
                        relationship_type='HAS_DATA_FOR',
                        properties={'derived_relationship': True}
                    ))
        
        # Create Theme -> Province relationships
        theme_province_pairs = set()
        for measurement in measurement_nodes:
            props = measurement.properties
            province = props.get('province')
            indicator = props.get('indicator')
            
            if province and indicator:
                theme_id = self.create_node_id('theme', indicator)
                province_id = self.create_node_id('province', province)
                pair = (theme_id, province_id)
                
                if pair not in theme_province_pairs:
                    theme_province_pairs.add(pair)
                    relationships.append(KGRelationship(
                        source=theme_id,
                        target=province_id,
                        relationship_type='MEASURED_IN',
                        properties={'derived_relationship': True}
                    ))
    
    def _deduplicate_nodes(self, nodes: List[KGNode]) -> List[KGNode]:
        """Remove duplicate nodes based on ID"""
        seen_ids = set()
        unique_nodes = []
        
        for node in nodes:
            if node.id not in seen_ids:
                seen_ids.add(node.id)
                unique_nodes.append(node)
        
        return unique_nodes
    
    def _deduplicate_relationships(self, relationships: List[KGRelationship]) -> List[KGRelationship]:
        """Remove duplicate relationships"""
        seen_relationships = set()
        unique_relationships = []
        
        for rel in relationships:
            rel_key = (rel.source, rel.target, rel.relationship_type)
            if rel_key not in seen_relationships:
                seen_relationships.add(rel_key)
                unique_relationships.append(rel)
        
        return unique_relationships
    
    def build_networkx_graph(self) -> nx.MultiDiGraph:
        """
        Build NetworkX graph from nodes and relationships
        
        Returns:
            NetworkX MultiDiGraph
        """
        logger.info("🔄 Building NetworkX graph...")
        
        # Add nodes
        for node in self.nodes:
            self.graph.add_node(
                node.id,
                label=node.label,
                node_type=node.node_type,
                **node.properties
            )
        
        # Add edges
        for rel in self.relationships:
            self.graph.add_edge(
                rel.source,
                rel.target,
                relationship_type=rel.relationship_type,
                **(rel.properties or {})
            )
        
        logger.info(f"✅ NetworkX graph built with {self.graph.number_of_nodes()} nodes and {self.graph.number_of_edges()} edges")
        
        return self.graph
    
    def load_to_neo4j(self, neo4j_config: Dict):
        """
        Load graph data to Neo4j database
        
        Args:
            neo4j_config: Neo4j connection configuration
        """
        try:
            from neo4j import GraphDatabase
            
            logger.info("🔄 Loading data to Neo4j...")
            
            driver = GraphDatabase.driver(
                neo4j_config['uri'],
                auth=(neo4j_config['username'], neo4j_config['password'])
            )
            
            with driver.session(database=neo4j_config.get('database')) as session:
                # Clear existing data
                session.run("MATCH (n) DETACH DELETE n")
                logger.info("🗑️  Cleared existing Neo4j data")
                
                # Create nodes
                for node in self.nodes:
                    session.run(
                        f"CREATE (n:{node.node_type} {{id: $id, label: $label}}) SET n += $properties",
                        id=node.id,
                        label=node.label,
                        properties=node.properties
                    )
                
                # Create relationships
                for rel in self.relationships:
                    session.run(
                        f"""
                        MATCH (a {{id: $source}})
                        MATCH (b {{id: $target}})
                        CREATE (a)-[r:{rel.relationship_type}]->(b)
                        SET r += $properties
                        """,
                        source=rel.source,
                        target=rel.target,
                        properties=rel.properties or {}
                    )
                
                # Create indexes for better performance
                session.run("CREATE INDEX IF NOT EXISTS FOR (n:Province) ON (n.id)")
                session.run("CREATE INDEX IF NOT EXISTS FOR (n:Theme) ON (n.id)")
                session.run("CREATE INDEX IF NOT EXISTS FOR (n:Year) ON (n.id)")
                session.run("CREATE INDEX IF NOT EXISTS FOR (n:DataPoint) ON (n.id)")
                
                logger.info(f"✅ Successfully loaded {len(self.nodes)} nodes and {len(self.relationships)} relationships to Neo4j")
            
            driver.close()
            
        except ImportError:
            logger.warning("⚠️  Neo4j driver not available. Skipping Neo4j loading.")
        except Exception as e:
            logger.error(f"❌ Failed to load data to Neo4j: {e}")
            raise
    
    def run_etl(self, neo4j_config: Dict = None) -> nx.MultiDiGraph:
        """
        Run the complete ETL pipeline
        
        Args:
            neo4j_config: Optional Neo4j configuration for loading
            
        Returns:
            NetworkX graph
        """
        logger.info("🚀 Starting Knowledge Graph ETL pipeline...")
        
        # Extract
        data = self.extract_data()
        
        # Transform
        self.transform_data(data)
        
        # Load to NetworkX
        graph = self.build_networkx_graph()
        
        # Optionally load to Neo4j
        if neo4j_config:
            try:
                self.load_to_neo4j(neo4j_config)
            except Exception as e:
                logger.warning(f"⚠️  Failed to load to Neo4j, continuing with NetworkX only: {e}")
        
        logger.info("🎉 ETL pipeline completed successfully!")
        
        return graph
    
    def get_statistics(self) -> Dict:
        """Get statistics about the built knowledge graph"""
        stats = {
            'total_nodes': len(self.nodes),
            'total_relationships': len(self.relationships),
            'node_types': {},
            'relationship_types': {},
            'entities': {
                'provinces': len(self.provinces),
                'themes': len(self.themes),
                'years': len(self.years),
                'sources': len(self.sources)
            }
        }
        
        # Count nodes by type
        for node in self.nodes:
            node_type = node.node_type
            stats['node_types'][node_type] = stats['node_types'].get(node_type, 0) + 1
        
        # Count relationships by type
        for rel in self.relationships:
            rel_type = rel.relationship_type
            stats['relationship_types'][rel_type] = stats['relationship_types'].get(rel_type, 0) + 1
        
        return stats


if __name__ == "__main__":
    # Example usage
    from config_kg import settings, get_neo4j_config
    
    etl = BPSKnowledgeGraphETL(settings.data_path)
    
    # Run ETL
    graph = etl.run_etl(neo4j_config=get_neo4j_config())
    
    # Print statistics
    stats = etl.get_statistics()
    print("\n📊 Knowledge Graph Statistics:")
    print(f"Nodes: {stats['total_nodes']}")
    print(f"Relationships: {stats['total_relationships']}")
    print(f"Node types: {stats['node_types']}")
    print(f"Relationship types: {stats['relationship_types']}")
    print(f"Entities: {stats['entities']}")


# Alias for easier imports
KGETLPipeline = BPSKnowledgeGraphETL
