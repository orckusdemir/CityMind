"""Capture model inputs and outputs for evaluation."""


class RecordingProvider:
    def __init__(self, provider):
        self.provider = provider
        self.calls = []

    def generate(self, prompt, *, system_prompt=None):
        response = self.provider.generate(
            prompt, system_prompt=system_prompt
        )
        self.calls.append({
            "prompt": prompt,
            "system_prompt": system_prompt,
            "response": response,
        })
        return response

    @property
    def closed(self):
        return self.provider.closed

    def close(self):
        self.provider.close()
