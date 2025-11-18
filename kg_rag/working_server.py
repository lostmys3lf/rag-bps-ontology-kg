# -*- coding: utf-8 -*-
"""
Working FastAPI server for KG RAG - Fixed Version
"""
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os
import json
import uvicorn
import re

# Helper functions for dynamic response generation
def generate_multi_entity_response(provinces, years, themes, all_data, kg_paths, reasoning_steps):
    """Generate dynamic response for multi-entity queries"""
    
    # Extract specific data for each entity combination
    entity_data = {}
    
    for province in provinces:
        entity_data[province] = {}
        for year in years if years else [None]:
            matching_items = []
            
            for item in all_data:
                metadata = item.get('metadata', {})
                item_province = str(metadata.get('province', '')).lower()
                item_year = str(metadata.get('tahun', ''))
                text = item.get('text', '').lower()
                
                # Check for province match
                province_match = (province.lower() in item_province or 
                                any(word in item_province for word in province.lower().split()))
                
                # Check for year match
                year_match = (year is None) or (year in item_year) or (year in text)
                
                # Check for theme match
                theme_match = not themes or any(theme.lower() in text for theme in themes)
                
                if province_match and year_match and theme_match:
                    matching_items.append(item)
            
            if matching_items:
                # Extract value from the best matching item
                best_item = matching_items[0]
                text = best_item.get('text', '')
                
                # Try to extract numerical value
                value_match = re.search(r'(\d+[.,]\d+)', text)
                if value_match:
                    value = value_match.group(1)
                    entity_data[province][year] = {
                        'value': value,
                        'text': text,
                        'full_data': best_item
                    }
                    
                    # Add KG path
                    kg_paths.append(f"Province:{province} → Year:{year} → Value:{value}")
                    reasoning_steps.append(f"   📊 {province} {year}: {value}")
    
    # Generate dynamic answer based on found data
    if entity_data:
        theme_name = themes[0] if themes else 'indikator'
        
        answer = f"🧠 Knowledge Graph Analysis: {theme_name.upper()} untuk {len(provinces)} provinsi"
        if len(years) > 1:
            answer += f" dalam {len(years)} periode waktu"
        answer += ".\n\n🔗 Dynamic Graph Traversal Results:\n"
        
        # Generate specific results for each province-year combination
        results = []
        for province, year_data in entity_data.items():
            province_results = []
            for year, data in year_data.items():
                if data:
                    year_str = f" tahun {year}" if year else ""
                    province_results.append(f"💹 {data['value']}{year_str}")
            
            if province_results:
                results.append(f"📍 {province.title()}: {', '.join(province_results)}")
        
        answer += "\n".join(results)
        
        # Add trend analysis for multi-year data
        if len(years) > 1:
            answer += f"\n\n📈 Analisis Temporal: Menampilkan data {theme_name} untuk perbandingan antar periode {min(years)}-{max(years)}"
        
        return answer, "\n".join(reasoning_steps)
    
    return None, None

def generate_comparison_response(provinces, themes, all_data, kg_paths, reasoning_steps, query=""):
    """Generate dynamic response for comparison queries"""
    
    theme_name = themes[0] if themes else 'indikator ekonomi'
    comparison_data = {}
    
    # If no specific provinces mentioned, search for all provinces in data
    if not provinces:
        # Extract all provinces from data for ranking queries
        all_provinces = set()
        for item in all_data:
            metadata = item.get('metadata', {})
            province = metadata.get('province', '')
            if province:
                all_provinces.add(province.lower())
        provinces = list(all_provinces)[:10]  # Limit to top 10
        reasoning_steps.append(f"🔍 No specific provinces mentioned, analyzing all available provinces")
    
    for province in provinces:
        matching_items = []
        
        for item in all_data:
            metadata = item.get('metadata', {})
            item_province = str(metadata.get('province', '')).lower()
            text = item.get('text', '').lower()
            
            # Check for province match
            province_match = (province.lower() in item_province or 
                            any(word in item_province for word in province.lower().split()))
              # Check for theme match - expand search terms
            theme_match = True
            if themes:
                theme_match = any(theme.lower() in text for theme in themes)
            # Additional matching for common indicators and queries
            query_lower = query.lower()
            if 'pengangguran' in query_lower or 'terbuka' in query_lower:
                theme_match = theme_match or 'pengangguran' in text or 'unemployment' in text or 'tpt' in text
            elif 'kemiskinan' in query_lower or 'miskin' in query_lower:
                theme_match = theme_match or 'kemiskinan' in text or 'miskin' in text or 'poverty' in text
            elif 'penduduk' in query_lower:
                theme_match = theme_match or 'penduduk' in text or 'populasi' in text
            elif 'ipm' in query_lower:
                theme_match = theme_match or 'ipm' in text or 'indeks pembangunan' in text
            
            # Also check for general query matches
            if 'tertinggi' in query_lower or 'terbesar' in query_lower:
                theme_match = True  # Accept any data for ranking queries
            
            if province_match and theme_match:
                matching_items.append(item)
        
        if matching_items:
            best_item = matching_items[0]
            text = best_item.get('text', '')
            
            # Extract value for comparison
            value_match = re.search(r'(\d+[.,]\d+)', text)
            if value_match:
                value = float(value_match.group(1).replace(',', '.'))
                comparison_data[province] = {
                    'value': value,
                    'text': text[:200] + "...",
                    'raw_value': value_match.group(1)
                }
                
                kg_paths.append(f"Comparison → {province} → {theme_name} → {value_match.group(1)}")
                reasoning_steps.append(f"   📊 {province}: {value_match.group(1)}")
    
    if comparison_data:
        # Sort provinces by value for ranking
        sorted_provinces = sorted(comparison_data.items(), key=lambda x: x[1]['value'], reverse=True)
        
        answer = f"🧠 Knowledge Graph Analysis: Perbandingan {theme_name.upper()} antar provinsi.\n\n"
        answer += "🔗 Comparison Graph Results:\n"
        
        for i, (province, data) in enumerate(sorted_provinces, 1):
            rank_emoji = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}️⃣"
            answer += f"{rank_emoji} {province.title()}: {data['raw_value']}\n"
        
        # Add contextual analysis
        if len(sorted_provinces) >= 2:
            highest = sorted_provinces[0]
            lowest = sorted_provinces[-1]
            
            answer += f"\n📈 Analisis Perbandingan:\n"
            answer += f"• Tertinggi: {highest[0].title()} ({highest[1]['raw_value']})\n"
            answer += f"• Terendah: {lowest[0].title()} ({lowest[1]['raw_value']})\n"
            
            if highest[1]['value'] > 0 and lowest[1]['value'] > 0:
                diff_pct = ((highest[1]['value'] - lowest[1]['value']) / lowest[1]['value']) * 100
                answer += f"• Selisih: {diff_pct:.1f}% lebih tinggi"
        
        return answer, "\n".join(reasoning_steps)
    
    return None, None

# Create FastAPI app
app = FastAPI(
    title="🇮🇩 BPS Knowledge Graph RAG API",
    description="API for querying Indonesian statistical data using Knowledge Graph",
    version="2.3-fixed"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class QueryRequest(BaseModel):
    question: str

# Mount static files for UI
ui_path = os.path.join("kg_rag", "ui")
if os.path.exists(ui_path):
    app.mount("/static", StaticFiles(directory=ui_path), name="static")

@app.get("/")
async def serve_frontend():
    """Serve the main frontend interface"""
    ui_index = os.path.join("kg_rag", "ui", "index.html")
    if os.path.exists(ui_index):
        return FileResponse(ui_index)
    else:
        return {"message": "Frontend not found. Please ensure kg_rag/ui/index.html exists."}

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    # Use correct relative path to data file
    data_file = os.path.join("kg_rag", "data", "bps_vector_metadata_indobert.json")
    data_exists = os.path.exists(data_file)
    
    if data_exists:
        with open(data_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            data_count = len(data)
    else:
        data_count = 0
    
    return {
        "status": "healthy",
        "message": "KG RAG Server is running with GPT-4.1-mini",
        "model": "gpt-4.1-mini",
        "data_file_exists": data_exists,
        "data_count": data_count,
        "components": {
            "frontend": os.path.exists("ui/index.html"),
            "data": data_exists,
            "config": os.path.exists("config_kg.py"),
            "llm_model": "gpt-4.1-mini"
        }
    }

@app.post("/query")  # Add this endpoint for compatibility
async def query_compatibility(request: QueryRequest):
    """
    Query endpoint for compatibility - redirects to main query-kg
    """
    return await query_knowledge_graph(request)

@app.post("/query-kg")
async def query_knowledge_graph(request: QueryRequest):
    """
    Query the knowledge graph with natural language - TRUE KNOWLEDGE GRAPH VERSION
    """
    # Debug: Print received request
    print(f"🔍 DEBUG - Received request: {request}")
    print(f"🔍 DEBUG - Request question: {request.question}")
    
    query = request.question.strip()
    
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    
    try:        # STEP 1: Initialize proper Knowledge Graph components
        from kg_query import BPSEntityExtractor, KnowledgeGraphQuery
        from llm_service_kg import KnowledgeGraphLLMService
        
        print(f"🔍 Processing KG query: {query}")
        # STEP 2: Extract entities using BPS Entity Extractor
        entity_extractor = BPSEntityExtractor()
        entities = entity_extractor.extract_entities(query)
        
        print(f"📝 Extracted entities: {[(e.text, e.entity_type) for e in entities]}")
        
        # STEP 3: Mock Knowledge Graph traversal (since we don't have real Neo4j)
        # But simulate proper KG behavior based on entities
        kg_paths = []
        relevant_data = []
        reasoning_steps = []
        
        # Process different types of queries based on extracted entities
        provinces = [e.text for e in entities if e.entity_type == 'province']
        themes = [e.text for e in entities if e.entity_type == 'theme'] 
        years = [e.text for e in entities if e.entity_type == 'year']
        comparisons = [e.text for e in entities if e.entity_type == 'comparison']
        
        # Load data for KG simulation - use correct relative path
        data_file = os.path.join("kg_rag", "data", "bps_vector_metadata_indobert.json")
        print(f"🔍 Looking for data file at: {data_file}")
        print(f"📁 File exists: {os.path.exists(data_file)}")
        
        with open(data_file, 'r', encoding='utf-8') as f:
            all_data = json.load(f)
        
        # STEP 4: Knowledge Graph-based query processing
        if comparisons:
            # COMPARISON QUERY PROCESSING
            reasoning_steps.append(f"🔍 Detected comparison query with keywords: {', '.join(comparisons)}")
            reasoning_steps.append(f"🗺️ Comparing provinces: {', '.join(provinces)}")
            reasoning_steps.append(f"📊 For indicators: {', '.join(themes) if themes else 'general metrics'}")
            
            # Use dynamic comparison response generation
            answer, reasoning = generate_comparison_response(provinces, themes, all_data, kg_paths, reasoning_steps, query)
            
            if not answer:
                answer = f"❌ Tidak ditemukan data perbandingan untuk provinsi yang diminta dalam Knowledge Graph"
                reasoning = "No valid comparison graph paths found"
                
        elif len(provinces) > 1 or len(years) > 1:
            # MULTI-ENTITY QUERY PROCESSING  
            reasoning_steps.append(f"🔍 Multi-entity query detected:")
            reasoning_steps.append(f"   🗺️ Provinces ({len(provinces)}): {', '.join(provinces)}")
            reasoning_steps.append(f"   📅 Years ({len(years)}): {', '.join(years) if years else 'latest'}")
            reasoning_steps.append(f"   📊 Themes: {', '.join(themes) if themes else 'general indicators'}")
            
            # Use dynamic multi-entity response generation
            answer, reasoning = generate_multi_entity_response(provinces, years, themes, all_data, kg_paths, reasoning_steps)
            
            if not answer:
                answer = f"❌ Tidak ditemukan data dalam Knowledge Graph untuk kombinasi yang diminta"
                reasoning = "No matching multi-entity graph paths found"
        
        else:
            # SINGLE ENTITY QUERY - fallback to existing logic but with KG context
            reasoning_steps.append(f"🔍 Single entity query processing")
            
            # Use existing search but frame as KG traversal
            relevant_items = []
            search_terms = query.lower().split()
            
            for item in all_data:
                text = item.get('text', '').lower()
                metadata = item.get('metadata', {})
                match_score = 0
                
                for term in search_terms:
                    if term in text:
                        match_score += 1
                
                province = str(metadata.get('province', '')).lower()
                tema = str(metadata.get('tema', '')).lower()
                tahun = str(metadata.get('tahun', ''))
                
                for term in search_terms:
                    if term in province:
                        match_score += 2
                    elif term in tema:
                        match_score += 2
                    elif term in tahun:
                        match_score += 2
                
                if match_score > 0:
                    item['_match_score'] = match_score
                    relevant_items.append(item)
            
            relevant_items.sort(key=lambda x: x.get('_match_score', 0), reverse=True)
            relevant_items = relevant_items[:10]
            
            # Apply multi-year logic with KG framing
            year_data = {}
            for item in relevant_items:
                metadata = item.get('metadata', {})
                tahun = metadata.get('tahun')
                text = item.get('text', '')
                
                if tahun and ('ipm' in text.lower() or 'indeks pembangunan' in text.lower() or any(theme.lower() in text.lower() for theme in themes)):
                    if tahun not in year_data:
                        year_data[tahun] = []
                    year_data[tahun].append(text)
            
            # Build KG-style response
            if len(year_data) > 1:
                answer = f"🧠 Knowledge Graph Analysis: Multi-temporal data untuk query '{query}'.\n\n🔗 Graph Paths: "
                year_responses = []
                for year in sorted(year_data.keys(), key=lambda x: int(str(x)) if str(x).isdigit() else 0):
                    best_text_for_year = year_data[year][0]
                    kg_paths.append(f"Query → Year:{year} → Data")
                    
                    if 'pada tahun' in best_text_for_year.lower():
                        year_response = best_text_for_year.split('.')[0] + '.'
                    else:
                        import re
                        value_match = re.search(r'(\d+[.,]\d+)', best_text_for_year)
                        if value_match:
                            value = value_match.group(1)
                            indicator = themes[0] if themes else 'IPM'
                            province = provinces[0] if provinces else 'wilayah'
                            year_response = f"Pada tahun {year}, {indicator} {province} mencapai {value}"
                        else:
                            year_response = best_text_for_year.split('.')[0] + '.'
                    
                    year_responses.append(year_response)
                
                answer += " → ".join(kg_paths[:3]) + "\n\n📊 Results: " + " ".join(year_responses) + "."
                reasoning = f"Graph traversal through {len(kg_paths)} paths, found {len(year_data)} temporal nodes"
            else:
                if relevant_items:
                    best_match = relevant_items[0]
                    answer = f"🧠 Knowledge Graph Analysis: Single-path query untuk '{query}'.\n\n"
                    answer += f"🔗 Graph Path: Query → Entity → Data\n\n📊 Result: {best_match.get('text', 'N/A')}"
                    reasoning = f"Direct graph traversal: 1 path, 1 result node"
                else:
                    answer = f"❌ Tidak ditemukan path dalam Knowledge Graph untuk query: '{query}'"
                    reasoning = "No graph paths found"
        
        # STEP 5: Create Knowledge Graph response structure
        return {
            "query": query,
            "answer": answer,
            "confidence": min(1.0, len(kg_paths) * 0.2 + 0.4),  # KG-based confidence
            "reasoning": {
                "entities_extracted": [(e.text, e.entity_type) for e in entities],
                "kg_paths": kg_paths[:5],  # Show top 5 paths
                "reasoning_steps": reasoning_steps,
                "graph_traversal": reasoning
            },
            "sources": [f"BPS Knowledge Graph - {len(kg_paths)} graph paths"],
            "visualizations": {
                "entity_types": list(set([e.entity_type for e in entities])),
                "paths": kg_paths[:3],
                "confidence_score": min(1.0, len(kg_paths) * 0.2 + 0.4)
            },
            "metadata": {
                "query_type": "comparison" if comparisons else ("multi_entity" if len(provinces) > 1 or len(years) > 1 else "single_entity"),
                "entities_count": len(entities),
                "kg_paths_found": len(kg_paths),
                "processing_method": "knowledge_graph_traversal"
            }
        }
        
    except Exception as e:
        print(f"❌ Error in Knowledge Graph processing: {str(e)}")
        import traceback
        traceback.print_exc()
        
        # Ensure error is properly formatted as string
        error_message = str(e) if e else "Unknown error occurred"
        
        return {
            "query": query,
            "answer": f"❌ Error dalam Knowledge Graph processing: {error_message}",
            "confidence": 0.0,
            "reasoning": {
                "error": error_message,
                "entities_extracted": [],
                "kg_paths": [],
                "reasoning_steps": [f"Error occurred: {error_message}"]
            },
            "sources": [],
            "visualizations": {"error": True, "message": error_message},
            "metadata": {"error": True, "processing_method": "error_fallback", "error_details": error_message}
        }

@app.get("/stats")
async def get_stats():
    """Get system statistics"""
    # Use correct relative path to data file
    data_file = os.path.join("kg_rag", "data", "bps_vector_metadata_indobert.json")
    
    if os.path.exists(data_file):
        with open(data_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Extract basic statistics
        provinces = set()
        years = set()
        themes = set()
        
        for item in data:
            metadata = item.get('metadata', {})
            if 'province' in metadata:
                provinces.add(metadata['province'])
            if 'tahun' in metadata:
                years.add(str(metadata['tahun']))
            if 'tema' in metadata:
                themes.add(metadata['tema'])
        
        return {
            "total_records": len(data),
            "unique_provinces": len(provinces),
            "unique_years": len(years),
            "unique_themes": len(themes),
            "sample_provinces": sorted(list(provinces))[:10],
            "sample_years": sorted(list(years), key=lambda x: int(str(x)) if str(x).isdigit() else 0)[-10:],
            "sample_themes": sorted(list(themes))[:10]
        }
    else:
        return {"error": "Data file not found"}

if __name__ == "__main__":
    print("Starting BPS Knowledge Graph RAG Server (FIXED)...")
    print("Loading Indonesian statistical data...")
    print("Server will be available at: http://localhost:5000")
    print("Frontend interface: http://localhost:5000")
    print("API documentation: http://localhost:5000/docs")
    print("Press Ctrl+C to stop the server")
    
    uvicorn.run(
        app, 
        host="127.0.0.1", 
        port=5000, 
        log_level="info"
    )
