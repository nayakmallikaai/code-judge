import java.util.*;

class LRUCache {
    private int capacity;
    private LinkedHashMap<Integer, Integer> cache;

    public LRUCache(int capacity) {
        this.capacity = capacity;
        this.cache = new LinkedHashMap<Integer, Integer>(capacity, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry eldest) {
                return size() > capacity;
            }
        };
    }

    public int get(int key) {
        return cache.getOrDefault(key, -1);
    }

    public void put(int key, int value) {
        cache.put(key, value);
    }
}

class Solution {
    public static List<Integer> runLRUOperations(int capacity, List<List<String>> operations) {
        LRUCache cache = new LRUCache(capacity);
        List<Integer> results = new ArrayList<>();
        for (List<String> op : operations) {
            if (op.get(0).equals("put")) {
                cache.put(Integer.parseInt(op.get(1)), Integer.parseInt(op.get(2)));
                results.add(null);
            } else if (op.get(0).equals("get")) {
                results.add(cache.get(Integer.parseInt(op.get(1))));
            }
        }
        return results;
    }
}
