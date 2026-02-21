"""
Qwen LLM integration via Ollama.
Why Ollama: Local inference, no API costs, privacy-preserving.
"""

from typing import AsyncIterator, Optional, List, Dict, Any
import aiohttp
from langchain.schema import BaseMessage, HumanMessage, SystemMessage, AIMessage
from langchain.callbacks.manager import CallbackManagerForLLMRun
from langchain.llms.base import LLM
from langchain.chat_models.base import BaseChatModel
from langchain.schema.output import ChatGeneration, ChatResult

from config.settings import settings


class QwenClient(BaseChatModel):
    """
    LangChain-compatible chat model for Qwen via Ollama.
    Uses streaming for better UX with long code responses.
    """
    
    base_url: str = settings.OLLAMA_BASE_URL
    model: str = settings.QWEN_MODEL
    temperature: float = settings.QWEN_TEMPERATURE
    max_tokens: int = settings.QWEN_MAX_TOKENS
    
    @property
    def _llm_type(self) -> str:
        return "qwen-ollama"
    
    @property
    def _identifying_params(self) -> Dict[str, Any]:
        return {
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens
        }
    
    def _convert_messages(self, messages: List[BaseMessage]) -> List[Dict[str, str]]:
        """Convert LangChain messages to Ollama format."""
        ollama_messages = []
        
        for msg in messages:
            if isinstance(msg, SystemMessage):
                role = "system"
            elif isinstance(msg, HumanMessage):
                role = "user"
            elif isinstance(msg, AIMessage):
                role = "assistant"
            else:
                role = "user"
            
            ollama_messages.append({
                "role": role,
                "content": msg.content
            })
        
        return ollama_messages
    
    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> ChatResult:
        """
        Synchronous generation (required by LangChain interface).
        """
        import requests
        
        ollama_messages = self._convert_messages(messages)
        
        payload = {
            "model": self.model,
            "messages": ollama_messages,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.max_tokens,
                "stop": stop or []
            }
        }
        
        response = requests.post(
            f"{self.base_url}/api/chat",
            json=payload,
            timeout=300
        )
        response.raise_for_status()
        
        result = response.json()
        content = result["message"]["content"]
        
        # Create ChatGeneration
        generation = ChatGeneration(
            message=AIMessage(content=content),
            generation_info={"finish_reason": "stop"}
        )
        
        return ChatResult(generations=[generation])
    
    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> ChatResult:
        """
        Async generation for better performance in FastAPI.
        """
        ollama_messages = self._convert_messages(messages)
        
        payload = {
            "model": self.model,
            "messages": ollama_messages,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.max_tokens,
                "stop": stop or []
            }
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=300)
            ) as response:
                response.raise_for_status()
                result = await response.json()
        
        content = result["message"]["content"]
        
        generation = ChatGeneration(
            message=AIMessage(content=content),
            generation_info={"finish_reason": "stop"}
        )
        
        return ChatResult(generations=[generation])
    
    async def astream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        **kwargs
    ) -> AsyncIterator[str]:
        """
        Streaming generation for real-time responses.
        """
        ollama_messages = self._convert_messages(messages)
        
        payload = {
            "model": self.model,
            "messages": ollama_messages,
            "stream": True,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.max_tokens,
                "stop": stop or []
            }
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=300)
            ) as response:
                async for line in response.content:
                    if line:
                        import json
                        try:
                            data = json.loads(line)
                            if "message" in data and "content" in data["message"]:
                                yield data["message"]["content"]
                        except json.JSONDecodeError:
                            continue


# Convenience function for creating the LLM
def create_qwen_llm() -> QwenClient:
    """Factory function to create Qwen client with default settings."""
    return QwenClient()