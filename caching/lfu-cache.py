# https://leetcode.com/problems/lfu-cache/

from collections import defaultdict


class Node:
    def __init__(self, key, value, prev=None, nxt=None):
        self.key = key
        self.value = value
        self.freq = 1
        self.prev = prev
        self.next = nxt

class DLL:
    def __init__(self):
        self.head = Node(0, 0)
        self.tail = Node(0, 0)
        self.head.next = self.tail
        self.tail.prev = self.head

    def insert(self, new_node):
        # Insert immediately after head
        new_node.next = self.head.next
        new_node.prev = self.head

        self.head.next.prev = new_node
        self.head.next = new_node

    # removing where the node is present and changing its prev and next pointers only
    def remove(self, node):
        nxt, prev = node.next, node.prev
        prev.next = nxt
        nxt.prev = prev

class LFUCache:
    def __init__(self, capacity: int):
        self.capacity = capacity
        self.cache = {}  # Key to Node mapping
        self.freq_map = defaultdict(DLL)
        self.min_freq = 0

    def update(self, node):

        freq = node.freq
        self.freq_map[freq].remove(node)  # remove node from its prev frequency list

        # check if that freq is empty, if yes remove from cache
        if (
            self.min_freq == freq
            and self.freq_map[freq].head.next == self.freq_map[freq].tail
        ):
            self.min_freq += 1  # increase min_freq
            del self.freq_map[freq]

        node.freq += 1  # give incremented freq to the node

        # insert front of that freq list
        self.freq_map[node.freq].insert(node)

    def get(self, key: int) -> int:
        if key in self.cache:
            node = self.cache[key]
            self.update(node)
            return node.value
        return -1

    def put(self, key: int, value: int) -> None:

        # update value, increase freq and change location
        if key in self.cache:
            node = self.cache[key]
            node.value = value
            self.update(node)

        # If not present first check the present capacity if full remove node from min_freq list the rear one.
        # And, then add new node at the fornt of min_freq list.
        else:
            if len(self.cache) == self.capacity:
                min_freq_list = self.freq_map[self.min_freq]
                del self.cache[min_freq_list.tail.prev.key]
                min_freq_list.remove(min_freq_list.tail.prev)

            new_node = Node(key, value)
            self.cache[key] = new_node
            self.freq_map[1].insert(new_node)
            self.min_freq = 1

ope = [
    "LFUCache",
    "put",
    "put",
    "get",
    "put",
    "get",
    "get",
    "put",
    "get",
    "get",
    "get",
]
cache = [[2], [1, 1], [2, 2], [1], [3, 3], [2], [3], [4, 4], [1], [3], [4]]

lfu = LFUCache(cache[0][0])
for i in range(1, len(ope)):
    if ope[i] == "put":
        lfu.put(*cache[i])
    elif ope[i] == "get":
        print(lfu.get(*cache[i]))

'''
# Important Variant:

    A question very similar to designing LFU cache was asked. 

    The only difference was there were changes in key-value eviction property. 

    Keys were numbers. Values were in the format [ Content : String, Score : INT].

    Once we have accessed a key-value pair, the score was supposed to increase by 1. 

    We can only evict those values whose score is even.
'''
class Node:
    def __init__(self, key, content, score):
        self.key = key
        self.content = content
        self.score = score
        self.prev = None
        self.next = None

class DLL:
    def __init__(self):
        # Dummy head aur tail taaki boundary conditions handle na karni padein
        self.head = Node(None, None, None)
        self.tail = Node(None, None, None)
        self.head.next = self.tail
        self.tail.prev = self.head
        self._size = 0

    def insert(self, node):
        """Node ko list ke end (tail se pehle) mein add karta hai (Most Recently Used)."""
        p = self.tail.prev
        p.next = node
        node.prev = p
        node.next = self.tail
        self.tail.prev = node
        self._size += 1

    def remove(self, node):
        """Kisi bhi node ko list se remove karta hai."""
        p = node.prev
        n = node.next
        p.next = n
        n.prev = p
        self._size -= 1

    def remove_head(self):
        """Sabse purana node (head ke baad wala) remove karta hai (Least Recently Used)."""
        if self._size == 0:
            return None
        oldest_node = self.head.next
        self.remove(oldest_node)
        return oldest_node

    def is_empty(self):
        return self._size == 0

class LFUEvenCache:
    def __init__(self, capacity: int):
        self.capacity = capacity
        self.cache = {}        # key -> Node
        self.freq_map = defaultdict(DLL)    # score -> DLL
        self.min_score = float('inf')  # Minimum score present in cache (for eviction)

    def _update_score(self, node):
        """Node ka score 1 se badhata hai aur use nayi score list mein move karta hai."""

        old_score = node.score

        # 1. Purani score list se remove karo
        self.freq_map[old_score].remove(node)

        if self.freq_map[old_score].is_empty():
            del self.freq_map[old_score]
            # Agar yahi min_score wali list thi, to min_score ko bump karo
            # (kyunki score sirf +1 hota hai, baaki sab >= old_score + 1)
            if old_score == self.min_score:
                self.min_score += 1

        # 2. Score badhao
        node.score += 1
        new_score = node.score

        # 3. Nayi score list mein daalo
        if new_score not in self.freq_map:
            self.freq_map[new_score] = DLL()

        self.freq_map[new_score].insert(node)

        self.freq_map[new_score]._size = len(self.freq_map[new_score]._size)

    def get(self, key: int) -> str:
        if key not in self.cache:
            return "Not Found"
        
        node = self.cache[key]
        self._update_score(node)  # Access hone par score +1 hoga
        return node.content

    def put(self, key: int, content: str, initial_score: int):

        # Case 1: Key pehle se exist karti hai (Sirf update hoga)
        if key in self.cache:
            node = self.cache[key]
            node.content = content
            self._update_score(node)
            return

        # Case 2: Cache full hai, Eviction karna padega
        if len(self.cache) >= self.capacity:
            evicted = self._evict_even_score_node()
            if not evicted:
                return "Eviction failed: No even score found to evict!"

        # Case 3: Naya node insert karo
        new_node = Node(key, content, initial_score)

        self.cache[key] = new_node

        if initial_score not in self.freq_map:
            self.freq_map[initial_score] = DLL()

        self.freq_map[initial_score].insert(new_node)

        # min_score update karo agar naya score chhota hai
        if initial_score < self.min_score:
            self.min_score = initial_score

        self.freq_map[initial_score]._size = len(self.freq_map[initial_score])

    def _evict_even_score_node(self) -> bool:

        if not self.freq_map:
            return False

        candidates = None

        n = len(self.freq_map)

        score = self.min_score + 1 if self.min_score % 2 else self.min_score

        while n:
            if score in self.freq_map:
                candidates = self.freq_map[score]
                break
            score += 2
            n -= 1

        evicted_node = candidates.remove_head()
        if self.freq_map[score].is_empty():
            del self.freq_map[score]
        else:
            self.freq_map[score]._size = len(self.freq_map[score])

        del self.cache[evicted_node.key]

        self.min_score = min(self.freq_map.keys()) if self.freq_map else float('inf')

        print(f"Evicted Key: {evicted_node.key} (Score: {score})")

        return True