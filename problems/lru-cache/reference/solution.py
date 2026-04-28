from collections import OrderedDict

class LRUCache:
    def __init__(self, capacity: int):
        self.capacity = capacity
        self.cache = OrderedDict()

    def get(self, key: int) -> int:
        if key not in self.cache:
            return -1
        # Move to end (most recently used)
        self.cache.move_to_end(key)
        return self.cache[key]

    def put(self, key: int, value: int) -> None:
        if key in self.cache:
            self.cache.move_to_end(key)
        elif len(self.cache) == self.capacity:
            # Remove least recently used (first item)
            self.cache.popitem(last=False)
        self.cache[key] = value

def runLRUOperations(capacity, operations):
    """Execute LRU cache operations and return results."""
    cache = LRUCache(capacity)
    results = []
    for op in operations:
        if op[0] == "put":
            cache.put(int(op[1]), int(op[2]))
            results.append(None)
        elif op[0] == "get":
            results.append(cache.get(int(op[1])))
    return results
