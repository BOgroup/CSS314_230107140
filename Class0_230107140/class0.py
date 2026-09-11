"""Runnable examples for Parallel Computing — Class 0 Diagnostic."""


def linear_search(values, target):
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1


def binary_search(values, target):
    left, right = 0, len(values) - 1
    while left <= right:
        mid = (left + right) // 2
        if values[mid] == target:
            return mid
        if values[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1


def find_largest(numbers):
    largest = None
    for number in numbers:
        if largest is None or number > largest:
            largest = number
    return largest


def count_letters(letters):
    counts = {}
    for letter in letters:
        counts[letter] = counts.get(letter, 0) + 1
    return counts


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
    median = (value_at_rank(lower_rank) + value_at_rank(upper_rank)) / 2

    return {
        "minimum": minimum,
        "maximum": maximum,
        "average": total / count,
        "median": median,
        "scoring_at_least_90": high,
        "scoring_below_40": low,
    }


def main():
    # Task 1
    x = 5
    y = 2
    x = x + y
    y = x * 2
    x = y - x
    assert (x, y) == (7, 14)
    print("Task 1:", x, y)

    # Task 2
    numbers = [10, 20, 30, 40, 50]
    total = 0
    for i in range(len(numbers)):
        total = numbers[i]
    original = total
    total = 0
    for i in range(len(numbers)):
        total += numbers[i]
    assert (original, total) == (50, 150)
    print("Task 2: original =", original, "corrected =", total)

    # Task 3 (calculate the counts instead of printing millions of lines)
    counts = (10 * 10, 1000 * 1000, 10 * 1_000_000)
    assert counts == (100, 1_000_000, 10_000_000)
    print("Task 3:", counts)

    # Task 4
    n = 1_000_000
    print("Task 4: A =", n, "B =", n * n)

    # Task 6
    values = [3, 8, 12, 17, 24, 31, 45, 51, 63]
    linear = linear_search(values, 45)
    binary = binary_search(values, 45)
    assert linear == binary == 6
    print("Task 6: linear index =", linear, "binary index =", binary)

    # Task 7: demonstration with a small streamed dataset
    largest = find_largest(iter([-20, -2, -15, -3]))
    assert largest == -2
    print("Task 7: sample maximum =", largest)

    # Task 8
    letters = count_letters("A B A C B A D C A B".split())
    assert letters == {"A": 4, "B": 3, "C": 2, "D": 1}
    print("Task 8:", letters)

    # Task 9
    a = [[1, 2], [3, 4]]
    b = [[5, 6], [7, 8]]
    addition = [[a[i][j] + b[i][j] for j in range(2)] for i in range(2)]
    product = [[0, 0], [0, 0]]
    multiplications = 0
    for i in range(2):
        for j in range(2):
            for k in range(2):
                product[i][j] += a[i][k] * b[k][j]
                multiplications += 1
    assert addition == [[6, 8], [10, 12]]
    assert product == [[19, 22], [43, 50]]
    assert multiplications == 8
    print("Task 9: A+B =", addition, "A*B =", product,
          "multiplications =", multiplications)

    # Task 13: illustrative CPU/I/O example
    print("Task 13: example new runtime =", 6 / 2 + 4, "hours")

    # Task 15
    old_time = 59
    new_time = 50 + 9 / 10
    speedup = old_time / new_time
    reduction = (old_time - new_time) / old_time * 100
    print(f"Task 15: {new_time:.1f}s, {speedup:.3f}x speedup, "
          f"{reduction:.2f}% runtime reduction")

    # Task 16: sample dataset, not 10 million simulated marks
    result = analyze_marks(iter([0, 39, 40, 70, 90, 100]))
    assert result == {
        "minimum": 0, "maximum": 100, "average": 56.5,
        "median": 55.0, "scoring_at_least_90": 2,
        "scoring_below_40": 2,
    }
    assert analyze_marks(iter([20, 50, 100]))["median"] == 50
    assert analyze_marks(iter([90]))["median"] == 90
    print("Task 16:", result)
    print("All demonstration checks passed.")


if __name__ == "__main__":
    main()
