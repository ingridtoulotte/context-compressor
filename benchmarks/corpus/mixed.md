# Project Handoff

## Rules

- The service MUST respond in under 100ms at p99.
- All writes MUST be durable before returning 200.
- We decided to use Postgres as the single source of truth.
- Authentication is required for every write endpoint.
- Prefer composition over inheritance in this codebase.

## Recent Conversation

User: The service MUST respond in under 100ms at p99.
Assistant: Sure, happy to help!
User: Remember The service MUST respond in under 100ms at p99.
Assistant: Got it.

## Key File

```
==== src/store.py ====
import json, os

class Store:
    def __init__(self, path):
        self.path = path
        self._cache = {}

    def get(self, key):
        return self._cache.get(key)

    def put(self, key, value):
        self._cache[key] = value
        self._flush()

    def _flush(self):
        with open(self.path, 'w') as fh:
            json.dump(self._cache, fh)
```

## Key File (again, for reference)

```
==== src/store.py ====
import json, os

class Store:
    def __init__(self, path):
        self.path = path
        self._cache = {}

    def get(self, key):
        return self._cache.get(key)

    def put(self, key, value):
        self._cache[key] = value
        self._flush()

    def _flush(self):
        with open(self.path, 'w') as fh:
            json.dump(self._cache, fh)
```
