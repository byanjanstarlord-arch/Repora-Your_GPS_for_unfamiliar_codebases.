"""
Base Analyzer Interface for Repora
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any

class BaseAnalyzer(ABC):
    """
    Abstract base class for all language-specific source code analyzers.
    """
    language = "generic"

    @abstractmethod
    def can_handle(self, file_path: str) -> bool:
        """Determines if this analyzer can parse the specified file."""
        pass

    @abstractmethod
    def analyze(self, content: str, file_path: str) -> Dict[str, Any]:
        """
        Parses source file content and returns extracted symbols, relationships, and metadata.
        
        Returns:
            {
                "symbols": List[Dict],
                "relationships": List[Dict],
                "metadata": Dict
            }
        """
        pass
