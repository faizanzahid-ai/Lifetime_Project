"""Binary min-heap written from scratch, counting comparisons and moves."""


class MinHeap:
    def __init__(self):
        self.a = []
        self.comparisons = 0
        self.moves = 0
        self.pushes = 0
        self.pops = 0

    def __len__(self):
        return len(self.a)

    def push(self, x):
        a = self.a
        self.pushes += 1
        a.append(x)
        i = len(a) - 1
        while i:
            p = (i - 1) >> 1
            self.comparisons += 1
            if not x < a[p]:
                break
            a[i] = a[p]
            self.moves += 1
            i = p
        a[i] = x
        self.moves += 1

    def pop(self):
        a = self.a
        if not a:
            raise IndexError("pop from an empty queue")
        self.pops += 1
        top, x = a[0], a.pop()
        n = len(a)
        if n:
            i, c = 0, 1
            while c < n:
                if c + 1 < n:
                    self.comparisons += 1
                    if a[c + 1] < a[c]:
                        c += 1
                self.comparisons += 1
                if not a[c] < x:
                    break
                a[i] = a[c]
                self.moves += 1
                i, c = c, 2 * c + 1
            a[i] = x
            self.moves += 1
        return top
