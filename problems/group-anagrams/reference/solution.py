from collections import defaultdict

def groupAnagrams(strs):
    """Group anagrams together."""
    anagrams = defaultdict(list)
    for s in strs:
        key = ''.join(sorted(s))
        anagrams[key].append(s)
    return list(anagrams.values())
