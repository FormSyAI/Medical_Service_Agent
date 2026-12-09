"""Explicit startup configuration, never inferred from uploaded report text."""
import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit

@dataclass(frozen=True)
class ReportConfig:
    model_url: str = ''
    model_name: str = ''
    api_key: str = field(default='', repr=False)
    allow_external: bool = False
    model_timeout: float = 30

    def ready(self):
        try:
            p=urlsplit(self.model_url)
            return (self.allow_external and bool(self.api_key) and bool(self.model_name) and
                len(self.model_name)<=128 and p.scheme=='https' and bool(p.hostname) and
                not p.username and not p.password and not p.query and not p.fragment and p.path.endswith('/chat/completions'))
        except ValueError: return False

    @classmethod
    def from_env(cls):
        return cls(model_url=os.environ.get('REPORT_MODEL_URL',''),model_name=os.environ.get('REPORT_MODEL_NAME',''),
                   api_key=os.environ.get('REPORT_MODEL_API_KEY',''),allow_external=os.environ.get('REPORT_ALLOW_EXTERNAL')=='1')
