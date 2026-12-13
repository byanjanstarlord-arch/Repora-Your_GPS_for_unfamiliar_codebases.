"""
Repora Security and Privacy Module
Prevents sensitive files and credentials from being processed or leaked to AI providers.
"""
import re
import fnmatch
from html import escape

# File patterns that should never be read or passed to AI
SECRET_FILE_PATTERNS = [
    '.env',
    '.env.*',
    '*.pem',
    '*.key',
    '*.p12',
    '*.pfx',
    '*.pkcs12',
    'id_rsa',
    'id_rsa.*',
    'id_ed25519',
    'id_ed25519.*',
    'credentials.*',
    'secrets.*',
    '*.crt',
    '*.cer',
    'service-account.json',
    'service_account.json',
    'client_secret*.json',
    'token.json',
    '*.keystore',
    '*.jks',
    'config/secrets/*',
    'secrets/*',
    '.aws/credentials',
    '.npmrc',
    '.pypirc'
]

# Regex patterns for detecting and redacting secrets in code strings
SECRET_REGEXES = [
    # AWS Access Key ID
    (r'(?i)(AKIA[0-9A-Z]{16})', '[REDACTED_AWS_KEY]'),
    # Generic Private Key header
    (r'-----BEGIN ([A-Z ]*(?:PRIVATE KEY|CERTIFICATE))-----[\s\S]*?-----END \1-----', '[REDACTED_PRIVATE_KEY]'),
    # GitHub personal access tokens
    (r'(?i)(gh[pousr]_[A-Za-z0-9_]{36,255})', '[REDACTED_GITHUB_TOKEN]'),
    (r'github_pat_[A-Za-z0-9_]{30,255}', '[REDACTED_GITHUB_TOKEN]'),
    # Slack tokens
    (r'(xox[baprs]-[0-9a-zA-Z]{10,48})', '[REDACTED_SLACK_TOKEN]'),
    # JWT tokens
    (r'(eyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,})', '[REDACTED_JWT]'),
    # Generic API Keys / Secrets assignments
    (r'(?i)(api[_-]?key|secret|password|auth[_-]?token|access[_-]?token|private[_-]?key)\s*[:=]\s*["\']([a-zA-Z0-9_\-\.\/+=~]{8,128})["\']', 
     r'\1: "[REDACTED_SECRET]"'),
    (r"""(?im)(\b(?:api[_-]?key|secret|password|auth[_-]?token|access[_-]?token)["']?\s*[:=]\s*)(?:"[^"\r\n]*"|'[^'\r\n]*')""",
     r'\1"[REDACTED_SECRET]"'),
    # Database connection strings with passwords (e.g. postgres://user:pass@host)
    (r'(?i)([a-z]+:\/\/[a-zA-Z0-9_]+):([^@\s]+)@', r'\1:[REDACTED_PASSWORD]@'),
]


def is_secret_file(path: str) -> bool:
    """
    Checks if a file path matches secret file patterns.
    """
    normalized = path.strip().replace('\\', '/')
    filename = normalized.split('/')[-1]
    
    for pattern in SECRET_FILE_PATTERNS:
        # Check against full path and against basename
        if fnmatch.fnmatch(normalized.lower(), pattern.lower()) or fnmatch.fnmatch(filename.lower(), pattern.lower()):
            return True
        if fnmatch.fnmatch(normalized.lower(), "*/" + pattern.lower()):
            return True
        # Check directory prefix
        if pattern.endswith('/*') and normalized.lower().startswith(pattern[:-2].lower() + '/'):
            return True
            
    return False


def redact_secrets(text: str, *, preserve_lines: bool = False) -> str:
    """
    Scans text for common credential patterns and redacts them.
    """
    if not text:
        return text
        
    redacted = text
    for pattern, replacement in SECRET_REGEXES:
        if preserve_lines:
            redacted = re.sub(pattern, lambda match: match.expand(replacement) + "\n" * match.group().count("\n"), redacted)
        else:
            redacted = re.sub(pattern, replacement, redacted)
        
    return redacted


def wrap_untrusted_content(label: str, content: str) -> str:
    """
    Wraps untrusted repository, issue, or PR content in strict XML-style tags
    and neutralizes attempts to inject prompt instructions or override system guidance.
    """
    if not content:
        return f"<{label}>\n[Empty]\n</{label}>"

    # Redact secrets first
    sanitized = redact_secrets(content)

    # Neutralize common instruction override markers
    neutralized = re.sub(
        r'(?i)(ignore\s+all\s+previous\s+instructions|system\s+prompt|reveal\s+api\s+key|disregard\s+the\s+above)',
        '[REMOVED_INSTRUCTION_OVERRIDE_ATTEMPT]',
        sanitized
    )

    return f"<{label} type=\"untrusted_data\">\n{escape(neutralized, quote=False)}\n</{label}>"

