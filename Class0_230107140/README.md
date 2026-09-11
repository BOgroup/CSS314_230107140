# Parallel Computing — Class 0 Diagnostic

Worked solutions to Tasks 1–16 of the student handout. Python 3 is used for the programming examples. The companion `class0.py` contains runnable examples and checks.

## Part A — Programming

### Task 1 — Trace the Code

| Statement | x | y |
| --- | ---: | ---: |
| `x = 5` | 5 | Not defined |
| `y = 2` | 5 | 2 |
| `x = x + y` | 7 | 2 |
| `y = x * 2` | 7 | 14 |
| `x = y - x` | 7 | 14 |
| `print(x, y)` | 7 | 14 |

The final output is:

```text
7 14
```

### Task 2 — Find the Bug

The original program prints `50`, the last element of the list. It replaces `total` with the current element on every iteration instead of accumulating the sum. The intended result is the sum of all elements, which is 150.

```python
numbers = [10, 20, 30, 40, 50]
total = 0

for i in range(len(numbers)):
    total += numbers[i]

print(total)  # 150
```

### Task 3 — Nested Loops

The inner loop runs completely for every iteration of the outer loop. Therefore, the number of calls to `print()` is the product of their iteration counts.

| Case | Calculation | Calls |
| --- | --- | ---: |
| a | 10 × 10 | 100 |
| b | 1,000 × 1,000 | 1,000,000 |
| c | 10 × 1,000,000 | 10,000,000 |

The general time complexity is O(mn), where m and n are the two loop lengths.

## Part B — Algorithms & Complexity

### Task 4 — Which Is Faster?

Algorithm A visits each element once, so it performs approximately n operations: O(n). Algorithm B compares every element with every element, so it performs approximately n² comparisons: O(n²).

For n = 1,000,000:

- Algorithm A: about 1,000,000 operations.
- Algorithm B: about 1,000,000,000,000 comparisons (one trillion).

Algorithm B grows much faster. If it compares only distinct unordered pairs, it performs n(n − 1)/2 comparisons, which is still O(n²). For large arrays, Algorithm A requires far less work.

### Task 5 — Complexity Ranking

From fastest-growing to slowest-growing:

**2ⁿ > n² > n log₂ n > n > log₂ n > 1**

Exponential growth (2ⁿ) is the most problematic. Quadratic growth (n²) also becomes expensive for large inputs. Linearithmic growth (n log₂ n) is usually more practical, while linear, logarithmic and constant growth are generally better at scaling.

### Task 6 — Searching

List: `[3, 8, 12, 17, 24, 31, 45, 51, 63]`. Target: `45`.

**1. Linear search (sorting is unknown):** Compare the target with each value from the beginning: 3, 8, 12, 17, 24, 31, 45. The value is found after 7 comparisons at index 6 (position 7).

```python
values = [3, 8, 12, 17, 24, 31, 45, 51, 63]
for i, value in enumerate(values):
    if value == 45:
        print(i)
        break
```

**2. Binary search (the list is sorted):**

- The middle element at index 4 is 24. Since 45 > 24, search the right half (indices 5–8).
- The next middle element at index 6 is 45. The target is found.

```python
left, right = 0, len(values) - 1
while left <= right:
    mid = (left + right) // 2
    if values[mid] == 45:
        print(mid)
        break
    elif values[mid] < 45:
        left = mid + 1
    else:
        right = mid - 1
```

Binary search requires only 2 comparisons with list elements in this example. Its worst-case time complexity is O(log n), compared with O(n) for linear search, because it eliminates about half the remaining elements at each step.

## Part C — Data & Problem Solving

### Task 7 — Large Dataset

Read the integers one at a time. Keep the largest value found so far, updating it whenever a larger integer is encountered.

```python
def find_largest(numbers):
    largest = None
    for number in numbers:
        if largest is None or number > largest:
            largest = number
    return largest
```

Each of the 500 million integers must be examined once. A non-empty dataset requires n − 1 comparisons between integers. Time complexity is O(n), and extra memory is O(1) when streaming one value at a time. It is not necessary to store the entire dataset.

The data can also be read in chunks. Find the maximum of each chunk and then compare the chunk maxima to obtain the global maximum. If chunks are processed in parallel, the same final result is obtained. A fixed-size chunk buffer adds memory proportional to the chosen chunk size, not to the full dataset.

### Task 8 — Counting

Use a dictionary (hash map). Each letter is a key, and its number of occurrences is the value. Scan the sequence once and increase the count of each letter by one.

```python
letters = "A B A C B A D C A B".split()
counts = {}
for letter in letters:
    counts[letter] = counts.get(letter, 0) + 1
print(counts)
```

Output:

```text
{'A': 4, 'B': 3, 'C': 2, 'D': 1}
```

Expected time complexity: O(n). Extra memory: O(k), where k is the number of distinct letters.

### Task 9 — Matrix Operations

```text
A = [[1, 2], [3, 4]]
B = [[5, 6], [7, 8]]
```

Matrix addition adds corresponding elements:

```text
A + B = [[1+5, 2+6], [3+7, 4+8]]
      = [[6, 8], [10, 12]]
```

Matrix multiplication uses rows of A and columns of B:

```text
C[0][0] = 1*5 + 2*7 = 19
C[0][1] = 1*6 + 2*8 = 22
C[1][0] = 3*5 + 4*7 = 43
C[1][1] = 3*6 + 4*8 = 50

A × B = [[19, 22], [43, 50]]
```

The standard algorithm uses 4 output elements × 2 multiplications = **8 individual multiplications**, plus 4 additions.

## Part D — Systems Intuition

### Task 10 — CPU vs Memory

Three possible reasons for slow execution even with a fast CPU:

1. Limited memory bandwidth: the processor cannot receive array elements from RAM quickly enough.
2. Cache misses: the huge array does not fit in the CPU cache, so many values must be fetched from slower main memory.
3. Insufficient physical RAM: if the data does not fit in RAM, paging or swapping to storage can slow down the scan significantly.

The CPU can spend time waiting for data instead of doing useful computation.

### Task 11 — What Happens When You Run a Program?

The shell reads `./program` and asks the operating system to start the executable in the current directory. The operating system checks permissions, creates a process, prepares its virtual memory and loads or maps the program and required libraries. It gives the process a chance to run on the CPU. The CPU executes instructions, accesses data in memory and performs calculations. When the program requests output, the operating system passes the output to the terminal, where it is displayed. When the program exits, the operating system releases its resources. The shell then becomes ready for another command.

### Task 12 — Four Programs

| Program | Likely bottleneck |
| --- | --- |
| A | CPU processing capacity |
| B | RAM capacity or memory bandwidth |
| C | Storage I/O speed |
| D | Waiting for user input (human response time) |

All four can run concurrently, provided sufficient resources are available. The operating system schedules runnable processes according to its scheduling policy, priorities and available CPU cores. Processes blocked on input or storage usually do not need CPU time while waiting.

With multiple cores, runnable threads can execute in parallel. With one core, only one thread executes at a given instant, but the operating system switches between runnable threads rapidly. The four programs can still make progress concurrently, and CPU work can overlap with I/O waiting.

## Part E — Reasoning Challenges

### Task 13 — The Slow Program

Not necessarily. The processing time becomes 5 hours only if the entire workload runs twice as fast. If the new CPU is twice as fast but disk access, memory delays, networking or other work remain unchanged, the improvement will be smaller.

For example, if 6 hours are CPU calculations and 4 hours are unaffected I/O, doubling CPU speed gives:

```text
New time = 6 / 2 + 4 = 7 hours
```

The actual speedup depends on the bottleneck and how much of the program benefits from the faster hardware.

### Task 14 — Make It Faster

Possible improvements, while preserving the correct result:

- Profile the program and optimize the slowest sections first.
- Replace inefficient algorithms with faster ones.
- Use appropriate data structures, such as hash maps instead of repeated list searches.
- Avoid redundant calculations and unnecessary loops.
- Cache repeated computations when their inputs are unchanged.
- Use efficient built-in functions or optimized libraries.
- Process independent work in parallel across CPU cores, if worthwhile.
- Use vectorized operations or a GPU for suitable calculations.
- Reduce unnecessary file reads, writes and printing; use buffered I/O.
- Improve memory locality and avoid unnecessary copying and allocation.
- Process large datasets in suitable chunks to avoid swapping.
- Use compiler optimizations or move critical code into a faster implementation.
- Upgrade the actual limiting resource: CPU, RAM, storage or memory bandwidth.

Measure execution time before and after each change, and check that the results remain the same, including numerical accuracy where relevant.

### Task 15 — Bottleneck Identification

Original total time:

```text
2 + 2 + 50 + 3 + 2 = 59 seconds
```

A, B, D and E together take 9 seconds. After a 10× improvement, they take 0.9 seconds. C remains unchanged.

```text
New total = 50 + 9 / 10 = 50.9 seconds
Speedup = 59 / 50.9 ≈ 1.16×
Time saved = 59 - 50.9 = 8.1 seconds
Runtime reduction = 8.1 / 59 × 100 ≈ 13.7%
```

The optimized program is approximately 1.16 times as fast. Most optimization effort should go to C, which takes 50 out of 59 seconds (about 84.7% of the original runtime). Even removing all other work would leave 50 seconds.

## Final Challenge — Design the Algorithm

### Task 16 — 10 Million Student Marks

Assumption: marks are whole numbers from 0 to 100 inclusive. The handout gives the range but does not explicitly specify integer marks. With this assumption, a frequency array is sufficient for exact results.

**Algorithm**

1. Create a frequency array of 101 counters initialized to zero. Keep a running count, sum, minimum, maximum and counts for marks ≥90 and <40.
2. Read each mark once. Update the frequency for that mark and all the running statistics.
3. Calculate the average as total sum divided by the number of marks.
4. Calculate the exact median using cumulative frequencies. For 10,000,000 marks, the two middle positions in sorted order (one-based) are 5,000,000 and 5,000,001. Find both by walking through the 101 frequency counters, then average their values.

```python
def analyze_marks(marks):
    frequency = [0] * 101
    count = total = high = low = 0
    minimum, maximum = 100, 0

    for mark in marks:
        if not isinstance(mark, int) or not 0 <= mark <= 100:
            raise ValueError("Marks must be integers from 0 to 100")
        frequency[mark] += 1
        count += 1
        total += mark
        minimum = min(minimum, mark)
        maximum = max(maximum, mark)
        if mark >= 90:
            high += 1
        if mark < 40:
            low += 1

    if count == 0:
        raise ValueError("No marks provided")

    def value_at_rank(rank):
        cumulative = 0
        for mark, occurrences in enumerate(frequency):
            cumulative += occurrences
            if cumulative >= rank:
                return mark

    lower_rank = (count + 1) // 2
    upper_rank = count // 2 + 1
    median = (value_at_rank(lower_rank) +
              value_at_rank(upper_rank)) / 2

    return {
        "minimum": minimum,
        "maximum": maximum,
        "average": total / count,
        "median": median,
        "scoring_at_least_90": high,
        "scoring_below_40": low,
    }
```

**Complexity and memory:** Each of the 10 million marks is examined once. Finding the median requires at most two small scans of 101 counters, not another scan of the input. Time is O(n + 101) = O(n). With 64-bit counters, the frequency array requires 101 × 8 = 808 bytes, plus a few scalar variables and the input buffer. A normal Python list uses more memory because of Python object overhead, but the memory requirement is still O(101), or O(1) for the fixed score range. There is no need to store 10 million marks. The sum is at most 1,000,000,000; 64-bit integer accumulation is sufficient.

**Likely bottleneck:** Reading and parsing 10 million records may dominate if the data is stored in a file. If the data is already in memory, the scan, memory access or Python interpreter overhead may dominate. Profiling is needed to identify the actual bottleneck.

**How to make it faster:** Read the data in buffered chunks; use optimized numerical routines or a compiled loop. For parallel execution, give each worker a separate chunk and private frequency array, sum, count, minimum, maximum and threshold counts. Combine these by adding the frequency arrays, sums and counts and taking the global minimum and maximum. Then compute the median from the merged frequency array. This avoids contention on shared counters and preserves exact counts, ranks and integer sums. Compute the average only after combining the sums and counts.

**Example test:** For `[0, 39, 40, 70, 90, 100]`, the minimum is 0, maximum is 100, average is 56.5, median is 55, number scoring ≥90 is 2, and number scoring <40 is 2.

If marks can have decimal values rather than being integers, a 101-counter histogram cannot generally recover an exact median. For fixed decimal precision, a suitably expanded frequency array can be used. Otherwise, use an exact selection algorithm on stored marks or an external sort when they do not fit in memory; the other statistics can still be computed in one streaming pass.

## Running the examples

```bash
python3 class0.py
```

Only small demonstration datasets are used in the runnable checks; the 500-million-integer and 10-million-mark tasks describe scalable algorithms rather than requiring large datasets to be created.
