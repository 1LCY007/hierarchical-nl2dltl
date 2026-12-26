"""One OpenAI-compatible request, no retries or JSON repair."""
import os
import re
from dataclasses import dataclass, field


@dataclass
class Config:
    model: str = ''
    endpoint: str = ''
    temperature: float = 0.0
    max_tokens: int = 2048
    timeout: float = 120.0
    api_key: str = field(default='', repr=False)

    @classmethod
    def from_env(cls):
        return cls(model=os.getenv('NL2DLTL_MODEL', ''), endpoint=os.getenv('NL2DLTL_BASE_URL', ''),
                   temperature=float(os.getenv('NL2DLTL_TEMPERATURE', '0')),
                   max_tokens=int(os.getenv('NL2DLTL_MAX_TOKENS', '2048')),
                   timeout=float(os.getenv('NL2DLTL_TIMEOUT', '120')),
                   api_key=os.getenv('NL2DLTL_API_KEY', ''))

    def public(self):
        # Deliberately omit endpoint as well: custom URLs can contain credentials.
        return {key: getattr(self, key) for key in ('model', 'temperature', 'max_tokens', 'timeout')}


def redact(value, config):
    if isinstance(value, dict):
        return {redact(k, config): '[REDACTED]' if re.fullmatch(
            r'(?i)(api[_-]?key|authorization|password|secret|(?:access_|refresh_)?token)', str(k))
                else redact(v, config) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, config) for v in value]
    if isinstance(value, str):
        for secret in (config.api_key, config.endpoint):
            if secret:
                value = value.replace(secret, '[REDACTED]')
        return re.sub(r'(?i)(bearer\s+|sk-)[\w.-]+', '[REDACTED]', value)
    return value


class OpenAIClient:
    def __init__(self, config):
        self.config = config

    def generate(self, messages):
        c = self.config
        if not all((c.model, c.endpoint, c.api_key)):
            raise ValueError('Live inference requires NL2DLTL_MODEL, NL2DLTL_BASE_URL, NL2DLTL_API_KEY')
        if c.max_tokens <= 0 or c.timeout <= 0 or not 0 <= c.temperature <= 2:
            raise ValueError('invalid generation configuration')
        from openai import OpenAI
        with OpenAI(api_key=c.api_key, base_url=c.endpoint, timeout=c.timeout, max_retries=0) as client:
            response = client.chat.completions.create(model=c.model, messages=messages,
                                                       temperature=c.temperature, max_tokens=c.max_tokens)
        return {'raw_response': response.choices[0].message.content,
                'provider_response': response.model_dump(mode='json'),
                'usage': response.usage.model_dump() if response.usage else None}
