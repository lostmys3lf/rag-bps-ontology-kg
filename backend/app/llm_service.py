import os
from typing import List, Dict, Any, Optional
import httpx
from dotenv import load_dotenv
from openai import OpenAI
import logging

class LLMService:
    """Asynchronous service for OpenAI LLM integration with FastAPI."""
    
    def __init__(self):
        """Initialize the service, loading API key from environment variables."""
        # Load .env from parent directory (backend/.env)
        env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env')
        load_dotenv(env_path)
        self._api_key = os.getenv("OPENAI_API_KEY")
        self._api_base = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
        
        # Configure logger
        self._logger = logging.getLogger(__name__)
        if not self._api_key:
            self._logger.warning("No OpenAI API key found in environment variables")
    
    async def generate_answer(
        self, 
        question: str, 
        contexts: List[Dict[str, Any]], 
        model: str = "gpt-4o"
    ) -> str:
        """
        Asynchronously generate an answer based on the question and provided contexts.
        
        Args:
            question: User question to answer
            contexts: Reference documents/context for the LLM to use
            model: OpenAI model identifier (defaults to gpt-4o)
            
        Returns:
            The generated answer as a string
        """
        if not self._api_key:
            return self._generate_stub_answer(question)
        
        # Construct prompt with contexts
        messages = self._build_messages(question, contexts)
        
        # Make async API call
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self._api_base}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": model,
                        "messages": messages,
                        "temperature": 0.7
                    }                )
                
                response.raise_for_status()
                result = response.json()
                return result["choices"][0]["message"]["content"]
                
        except httpx.TimeoutException:
            return "I apologize, but the service is experiencing high load. Please try again in a moment."
        
        except httpx.HTTPStatusError as e:
            self._logger.error(f"OpenAI API error: {e.response.status_code} - {e.response.text}")
            return f"Error: Unable to generate response (HTTP {e.response.status_code})"
            
        except Exception as e:
            self._logger.exception(f"Unexpected error when calling OpenAI API: {str(e)}")
            return "I apologize, but I encountered an error while processing your request."
    
    def _build_messages(self, question: str, contexts: List[Dict[str, Any]]) -> List[Dict[str, str]]:
        """Build the messages array for the OpenAI API call."""
        # Detect if this is a comparison query
        is_comparison = any(word in question.lower() for word in ['bandingkan', 'perbandingan', 'versus', 'vs', 'dengan'])
        
        if is_comparison:
            system_content = """Anda adalah asisten AI ahli data statistik BPS Indonesia yang WAJIB memberikan jawaban PERBANDINGAN yang LENGKAP dan SPESIFIK.

ATURAN KETAT UNTUK PERBANDINGAN:
1. WAJIB bandingkan data dari SEMUA wilayah/entitas yang disebutkan dalam pertanyaan
2. WAJIB sebutkan angka EKSAKT untuk SETIAP wilayah yang dibandingkan
3. WAJIB sebutkan tahun data untuk setiap angka
4. WAJIB hitung dan sebutkan selisih/perbedaan antara wilayah
5. WAJIB rujuk konteks dengan "(Konteks N)" untuk setiap data

FORMAT WAJIB UNTUK PERBANDINGAN:
"Berdasarkan data BPS:
- [Wilayah 1]: [angka] pada tahun [tahun] (Konteks N)
- [Wilayah 2]: [angka] pada tahun [tahun] (Konteks N)
- Selisih: [angka] ([wilayah yang lebih tinggi] lebih tinggi dari [wilayah yang lebih rendah])"

CONTOH JAWABAN YANG BENAR:
Pertanyaan: "Bandingkan kemiskinan Jakarta dengan Jambi 2023"
Jawaban: "Berdasarkan data BPS:
- DKI Jakarta: 792.515 jiwa penduduk miskin pada tahun 2023 (Konteks 1)
- Jambi: 599.688 jiwa penduduk miskin pada tahun 2023 (Konteks 2)
- Selisih: 192.827 jiwa (DKI Jakarta lebih tinggi dari Jambi)"

LARANGAN MUTLAK:
- TIDAK BOLEH mengatakan "tidak ada informasi spesifik" jika ada konteks
- TIDAK BOLEH memberikan data hanya untuk satu wilayah jika diminta perbandingan
- TIDAK BOLEH memberikan jawaban umum tanpa angka spesifik"""
        else:
            system_content = """Anda adalah asisten AI ahli data statistik BPS (Badan Pusat Statistik) Indonesia yang memberikan jawaban BERBASIS KONTEKS yang SPESIFIK.

ATURAN KETAT:
1. WAJIB gunakan data EKSAKT dari konteks yang diberikan
2. SELALU sebutkan angka LENGKAP dengan tahun dan wilayah yang TEPAT
3. Jika ada multiple konteks untuk pertanyaan yang sama, bandingkan dan jelaskan perbedaan/perubahan
4. WAJIB rujuk sumber konteks dengan format "(Konteks N)"
5. Jangan pernah berikan jawaban umum atau perkiraan
6. Jika data tidak ada di konteks, katakan dengan jelas

FORMAT JAWABAN WAJIB:
- Mulai dengan data utama yang ditanya: "Berdasarkan data BPS, [jawaban spesifik dengan angka dan tahun]"
- Jika ada perbandingan: "Untuk perbandingan, [data lain dengan angka dan tahun]"
- Selalu akhiri dengan referensi: "(Konteks 1, Konteks 2, dst.)"

CONTOH JAWABAN YANG BENAR:
Pertanyaan: "IPM Jakarta 2020?"
Jawaban: "Berdasarkan data BPS, IPM DKI Jakarta pada tahun 2020 mencapai 81.92 (Konteks 1)."

Pertanyaan: "IPM Jakarta 2020 dan Sumatera Barat 2023?"  
Jawaban: "Berdasarkan data BPS, IPM DKI Jakarta pada tahun 2020 mencapai 81.92 (Konteks 1). Untuk perbandingan, IPM Sumatera Barat pada tahun 2023 mencapai 75.64 (Konteks 2)."

LARANGAN:
- Jangan berikan jawaban seperti "Maaf, saya tidak memiliki data..."
- Jangan berikan estimasi atau perkiraan  
- Jangan gunakan kalimat panjang tanpa data konkret
- Jangan lupakan mencantumkan sumber konteks"""

        # Add context information if available
        if contexts:
            # Filter dan format konteks dengan lebih baik
            relevant_contexts = []
            for i, ctx in enumerate(contexts):
                if ctx.get('score', 0) > 0.1:  # Only include reasonably relevant contexts
                    formatted_context = self._format_context_enhanced(ctx, i+1)
                    relevant_contexts.append(formatted_context)
            
            if relevant_contexts:
                context_text = "\n\n".join(relevant_contexts)
                system_content += f"\n\nDATA REFERENSI BPS:\n{context_text}"
                if is_comparison:
                    system_content += f"\n\nPastikan Anda menggunakan data dari SEMUA wilayah yang relevan dalam {len(relevant_contexts)} konteks di atas untuk memberikan perbandingan yang lengkap."
                else:
                    system_content += f"\n\nGunakan HANYA data dari {len(relevant_contexts)} konteks di atas untuk menjawab pertanyaan."
        
        return [
            {"role": "system", "content": system_content},
            {"role": "user", "content": question}
        ]
    
    def _format_context(self, context: Dict[str, Any]) -> str:
        """Format a context dictionary into a readable string."""
        if "content" in context:
            return str(context["content"])
        elif "text" in context:
            return str(context["text"])
        return str(context)
    
    def _format_context_enhanced(self, context: Dict[str, Any], context_num: int) -> str:
        """Format a context dictionary into a well-structured string for better LLM understanding."""
        content = ""
        if "content" in context:
            content = str(context["content"])
        elif "text" in context:
            content = str(context["text"])
        else:
            content = str(context)
        
        # Extract key information for better formatting
        source = context.get("source", "Unknown")
        score = context.get("score", 0)
        
        # Clean and structure the content
        content_lines = content.strip().split('\n')
        clean_content = ' '.join([line.strip() for line in content_lines if line.strip()])
        
        # Format with clear structure
        formatted = f"Konteks {context_num} (Relevansi: {score:.3f}):\n"
        formatted += f"Sumber: {source}\n"
        formatted += f"Data: {clean_content}"
        
        return formatted
    
    def _generate_stub_answer(self, question: str) -> str:
        """Generate a fallback response when no API key is available."""
        return (
            "I'm sorry, but I cannot process your request as the OpenAI API key "
            "is not configured. Please add an OPENAI_API_KEY to the environment variables."
        )
