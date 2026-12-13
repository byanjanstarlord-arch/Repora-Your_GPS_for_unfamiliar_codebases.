"""
Repora Caching and Cache Invalidation Service
Manages analysis cache validity using Git Tree SHA and analysis versioning.
"""

CURRENT_ANALYSIS_VERSION = "0.3.2"

def is_analysis_fresh(existing_analysis, tree_sha: str) -> bool:
    """
    Checks whether an existing analysis is fresh and matches current tree SHA and analysis version.
    """
    if not existing_analysis:
        return False
        
    if existing_analysis.status != 'completed' or existing_analysis.quality.get("source_interrupted"):
        return False
        
    if getattr(existing_analysis, 'analysis_version', None) != CURRENT_ANALYSIS_VERSION:
        return False
        
    if tree_sha and getattr(existing_analysis, 'tree_sha', None) != tree_sha:
        return False
        
    return True
