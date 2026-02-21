"""
RAG evaluation framework with code-specific metrics.
Why: Quantify retrieval quality and answer relevance for iterative improvement.
"""

import json
import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from pathlib import Path
import statistics

from langchain.schema import Document

from config.settings import settings


@dataclass
class RetrievalMetrics:
    """Metrics for retrieval performance."""
    query: str
    retrieved_files: List[str]
    expected_files: List[str]
    latency_ms: float
    recall_at_k: float
    precision_at_k: float
    mrr: float  # Mean Reciprocal Rank
    ndcg: float  # Normalized Discounted Cumulative Gain
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AnswerMetrics:
    """Metrics for answer quality (manual or automated)."""
    query: str
    answer: str
    context_relevance: float  # 0-1, retrieved chunks relevant to query
    answer_faithfulness: float  # 0-1, answer grounded in context
    citation_accuracy: float  # 0-1, file paths/lines correct
    latency_ms: float


class RAGEvaluator:
    """
    Evaluates RAG pipeline performance.
    Supports both automated metrics and human evaluation.
    """
    
    def __init__(self, test_data_path: Optional[Path] = None):
        self.test_data_path = test_data_path or settings.EVALUATION_DATA_PATH
        self.results: List[RetrievalMetrics] = []
        self.answer_results: List[AnswerMetrics] = []
    
    def load_test_queries(self) -> List[Dict[str, Any]]:
        """
        Load test queries from JSON file.
        Format:
        [
            {
                "query": "How is auth implemented?",
                "expected_files": ["auth.py", "middleware.py"],
                "expected_answer_contains": ["jwt", "token"]
            }
        ]
        """
        if not self.test_data_path.exists():
            return []
        
        with open(self.test_data_path, 'r') as f:
            return json.load(f)
    
    def calculate_recall_at_k(
        self, 
        retrieved: List[str], 
        expected: List[str], 
        k: int = 5
    ) -> float:
        """
        Recall@K: Proportion of relevant docs found in top K.
        Formula: |{Relevant} ∩ {Retrieved}| / |{Relevant}|
        """
        retrieved_k = set(retrieved[:k])
        expected_set = set(expected)
        
        if not expected_set:
            return 0.0
        
        found = len(expected_set.intersection(retrieved_k))
        return found / len(expected_set)
    
    def calculate_precision_at_k(
        self, 
        retrieved: List[str], 
        expected: List[str], 
        k: int = 5
    ) -> float:
        """
        Precision@K: Proportion of retrieved docs that are relevant.
        Formula: |{Relevant} ∩ {Retrieved}| / |{Retrieved}|
        """
        retrieved_k = set(retrieved[:k])
        expected_set = set(expected)
        
        if not retrieved_k:
            return 0.0
        
        relevant = len(retrieved_k.intersection(expected_set))
        return relevant / len(retrieved_k)
    
    def calculate_mrr(
        self, 
        retrieved: List[str], 
        expected: List[str]
    ) -> float:
        """
        Mean Reciprocal Rank: 1 / rank of first relevant doc.
        If first relevant doc is at position 3, MRR = 1/3.
        """
        for i, doc in enumerate(retrieved, 1):
            if any(exp in doc for exp in expected):
                return 1.0 / i
        return 0.0
    
    def calculate_ndcg(
        self, 
        retrieved: List[str], 
        expected: List[str]
    ) -> float:
        """
        Normalized Discounted Cumulative Gain.
        Accounts for position of relevant docs (higher = better).
        """
        def dcg(relevances: List[float]) -> float:
            return sum(
                (2**rel - 1) / math.log2(i + 2) 
                for i, rel in enumerate(relevances)
            )
        
        import math
        
        # Binary relevance: 1 if in expected, 0 otherwise
        relevances = [
            1.0 if any(exp in doc for exp in expected) else 0.0 
            for doc in retrieved
        ]
        
        ideal_relevances = sorted(relevances, reverse=True)
        
        actual_dcg = dcg(relevances)
        ideal_dcg = dcg(ideal_relevances)
        
        if ideal_dcg == 0:
            return 0.0
        
        return actual_dcg / ideal_dcg
    
    def evaluate_retrieval(
        self,
        query: str,
        retrieved_docs: List[Document],
        expected_files: List[str],
        start_time: float
    ) -> RetrievalMetrics:
        """
        Evaluate a single retrieval operation.
        """
        end_time = time.time()
        latency_ms = (end_time - start_time) * 1000
        
        # Extract file paths from retrieved docs
        retrieved_files = [
            doc.metadata.get("file_path", "unknown") 
            for doc in retrieved_docs
        ]
        
        # Calculate metrics
        recall = self.calculate_recall_at_k(retrieved_files, expected_files)
        precision = self.calculate_precision_at_k(retrieved_files, expected_files)
        mrr = self.calculate_mrr(retrieved_files, expected_files)
        ndcg = self.calculate_ndcg(retrieved_files, expected_files)
        
        metrics = RetrievalMetrics(
            query=query,
            retrieved_files=retrieved_files,
            expected_files=expected_files,
            latency_ms=latency_ms,
            recall_at_k=recall,
            precision_at_k=precision,
            mrr=mrr,
            ndcg=ndcg
        )
        
        self.results.append(metrics)
        return metrics
    
    def evaluate_answer(
        self,
        query: str,
        answer: str,
        retrieved_context: str,
        latency_ms: float,
        human_ratings: Optional[Dict[str, float]] = None
    ) -> AnswerMetrics:
        """
        Evaluate generated answer quality.
        Can use automated heuristics or human ratings.
        """
        if human_ratings:
            # Use provided human evaluation
            metrics = AnswerMetrics(
                query=query,
                answer=answer,
                context_relevance=human_ratings.get("context_relevance", 0),
                answer_faithfulness=human_ratings.get("faithfulness", 0),
                citation_accuracy=human_ratings.get("citation_accuracy", 0),
                latency_ms=latency_ms
            )
        else:
            # Automated evaluation heuristics
            metrics = AnswerMetrics(
                query=query,
                answer=answer,
                context_relevance=self._auto_context_relevance(query, retrieved_context),
                answer_faithfulness=self._auto_faithfulness(answer, retrieved_context),
                citation_accuracy=self._auto_citation_accuracy(answer),
                latency_ms=latency_ms
            )
        
        self.answer_results.append(metrics)
        return metrics
    
    def _auto_context_relevance(self, query: str, context: str) -> float:
        """
        Automated relevance: Check query keywords appear in context.
        Simple heuristic: overlap of important words.
        """
        query_words = set(query.lower().split())
        context_words = set(context.lower().split())
        
        # Remove common stop words
        stop_words = {"the", "a", "an", "is", "are", "was", "were", "be", "been"}
        query_words -= stop_words
        
        if not query_words:
            return 0.0
        
        overlap = len(query_words.intersection(context_words))
        return min(overlap / len(query_words), 1.0)
    
    def _auto_faithfulness(self, answer: str, context: str) -> float:
        """
        Check if answer content appears in context (hallucination detection).
        Simple version: n-gram overlap.
        """
        answer_bigrams = set(self._get_bigrams(answer.lower()))
        context_bigrams = set(self._get_bigrams(context.lower()))
        
        if not answer_bigrams:
            return 0.0
        
        overlap = len(answer_bigrams.intersection(context_bigrams))
        return overlap / len(answer_bigrams)
    
    def _auto_citation_accuracy(self, answer: str) -> float:
        """
        Check if file paths mentioned in answer look valid.
        Looks for patterns like `file.py` or path-like strings.
        """
        import re
        
        # Find potential file references
        file_patterns = re.findall(r'`([^`]+\.[a-z]+)`|(\S+\/\S+\.[a-z]+)', answer)
        
        if not file_patterns:
            return 1.0  # No citations to check
        
        # Simple heuristic: does it look like a file path?
        valid_count = 0
        for match in file_patterns:
            path = match[0] or match[1]
            if '.' in path and '/' in path or path.endswith(('.py', '.js', '.ts', '.md')):
                valid_count += 1
        
        return valid_count / len(file_patterns)
    
    def _get_bigrams(self, text: str) -> List[str]:
        """Generate bigrams from text."""
        words = text.split()
        return [f"{words[i]} {words[i+1]}" for i in range(len(words)-1)]
    
    def generate_report(self) -> Dict[str, Any]:
        """
        Generate comprehensive evaluation report.
        """
        if not self.results:
            return {"error": "No evaluation data"}
        
        # Aggregate retrieval metrics
        retrieval_latencies = [r.latency_ms for r in self.results]
        report = {
            "retrieval": {
                "total_queries": len(self.results),
                "avg_recall_at_k": statistics.mean([r.recall_at_k for r in self.results]),
                "avg_precision_at_k": statistics.mean([r.precision_at_k for r in self.results]),
                "avg_mrr": statistics.mean([r.mrr for r in self.results]),
                "avg_ndcg": statistics.mean([r.ndcg for r in self.results]),
                "avg_latency_ms": statistics.mean(retrieval_latencies),
                "p95_latency_ms": statistics.quantiles(retrieval_latencies, n=20)[18] if len(retrieval_latencies) > 1 else retrieval_latencies[0],
            }
        }
        
        # Add answer metrics if available
        if self.answer_results:
            report["generation"] = {
                "total_answers": len(self.answer_results),
                "avg_context_relevance": statistics.mean([a.context_relevance for a in self.answer_results]),
                "avg_faithfulness": statistics.mean([a.answer_faithfulness for a in self.answer_results]),
                "avg_citation_accuracy": statistics.mean([a.citation_accuracy for a in self.answer_results]),
                "avg_latency_ms": statistics.mean([a.latency_ms for a in self.answer_results]),
            }
        
        # Per-query breakdown
        report["details"] = [r.to_dict() for r in self.results]
        
        return report
    
    def save_report(self, path: Optional[Path] = None):
        """Save evaluation report to JSON."""
        report = self.generate_report()
        output_path = path or Path("evaluation_report.json")
        
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        return output_path


# Example test queries template
DEFAULT_TEST_QUERIES = [
    {
        "query": "Where is the database configuration?",
        "expected_files": ["config.py", "database.py", "settings.py", "db.py"],
        "description": "Find database setup code"
    },
    {
        "query": "How is authentication implemented?",
        "expected_files": ["auth.py", "authentication.py", "middleware.py", "security.py"],
        "description": "Find auth implementation"
    },
    {
        "query": "Explain the main API routes",
        "expected_files": ["routes.py", "api.py", "main.py", "views.py"],
        "description": "Find route definitions"
    }
]


def create_test_data_template(path: Path):
    """Create example test queries file."""
    with open(path, 'w') as f:
        json.dump(DEFAULT_TEST_QUERIES, f, indent=2)