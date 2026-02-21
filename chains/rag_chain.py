"""
Production RAG chain using LCEL (LangChain Expression Language).
Structured, streaming-ready, and production-grade implementation.
"""

from typing import AsyncIterator, Dict, Any, List
from operator import itemgetter

from langchain.schema import Document, StrOutputParser
from langchain.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel, RunnableLambda

from config.settings import settings
from llm.qwen_client import create_qwen_llm
from retrieval.retriever import CodeRetriever
import re


# ======================================================
# Structured System Prompt
# ======================================================

RAG_SYSTEM_PROMPT = """You are an expert software engineer analyzing a codebase.

Provide clear, structured answers.

## Response Format

**Summary**
Brief 2-3 sentence overview.

**Key Points**
- Important detail 1
- Important detail 2
- Important detail 3

**Code References**
- `file/path.py` (lines X-Y) - short description

**Relevant Code**
```python
# Only most relevant 5-10 lines
````

Rules:

* Be concise (max 250 words)
* Always cite file paths + line numbers
* Bold important function names and variables
* If unsure, say: "I cannot find this information in the codebase"
* Never include markdown link syntax like [text](url)
  """

RAG_USER_TEMPLATE = """## Question
{question}

## Code Context

{context}

Provide structured answer following the format above.
"""

# ======================================================

# Code RAG Chain

# ======================================================

class CodeRAGChain:
    """Simplified RAG chain."""
    
    def __init__(self):
        self.llm = create_qwen_llm()
        self.retriever = CodeRetriever()
    
    def _format_context(self, docs: List[Document]) -> str:
        if not docs:
            return "No relevant code found."
        
        formatted = []
        for i, doc in enumerate(docs, 1):
            metadata = doc.metadata
            file_path = metadata.get("file_path", "unknown")
            line_start = metadata.get("line_start", "?")
            line_end = metadata.get("line_end", "?")
            entity_name = metadata.get("entity_name", "")
            
            header = f"### [{i}] {file_path} (Lines {line_start}-{line_end})"
            if entity_name:
                header += f" - {entity_name}"
            
            content = doc.page_content[:600]
            if len(doc.page_content) > 600:
                content += "\n... (truncated)"
            
            formatted.append(f"{header}\n```\n{content}\n```")
        
        return "\n\n".join(formatted)
    
    def _clean_answer(self, answer: str) -> str:
        answer = answer.replace("\n\n\n", "\n\n")
        answer = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'**\1**', answer)
        answer = answer.replace("```python\n\n", "```python\n")
        answer = answer.replace("\n\n```", "\n```")
        return answer.strip()
    
    async def ainvoke(self, question: str, filters: Dict[str, Any] = None) -> Dict[str, Any]:
        """Async invocation."""
        docs = self.retriever.hybrid_retrieve(
            query=question,
            filters=filters,
            top_k=settings.TOP_K_RETRIEVAL
        )
        
        context = self._format_context(docs)
        
        messages = [
            ("system", RAG_SYSTEM_PROMPT),
            ("human", RAG_USER_TEMPLATE.format(context=context, question=question))
        ]
        
        response = await self.llm.ainvoke(messages)
        answer = self._clean_answer(response.content)
        
        sources = []
        for doc in docs:
            score = doc.metadata.get("score", 0)
            score_pct = round(score * 100, 1) if score <= 1 else round(score, 1)
            
            sources.append({
                "file_path": doc.metadata.get("file_path", "unknown"),
                "line_numbers": f"{doc.metadata.get('line_start', '?')}-{doc.metadata.get('line_end', '?')}",
                "snippet": doc.page_content[:300] + "..." if len(doc.page_content) > 300 else doc.page_content,
                "score": score_pct
            })
        
        sources.sort(key=lambda x: x["score"], reverse=True)
        
        return {
            "answer": answer,
            "sources": sources,
            "retrieved_count": len(docs)
        }


rag_chain = CodeRAGChain()

