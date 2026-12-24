"""ExactCoverForge: exact minimum set cover, tuned for CPU time.

Subsets become integer bit masks; duplicates and dominated subsets are
dropped. Plain and rarity-weighted greedy covers, improved by redundant
removal and two-for-one swaps, give an upper bound. Size, packing, and
dual-weight bounds (element weights no subset sums above one) give a lower
bound. When they disagree, an iterative-deepening decision search branches
on the uncovered element contained in the fewest subsets. All subset gains
are maintained packed one per byte in a single integer, updated
incrementally down the recursion, which makes the gain bound (the largest
gains must reach the uncovered count) and its candidate threshold cheap.
Failed uncovered masks are memoized.
"""

import heapq
import itertools
import math
import os
import sys


def solve_one(universe, masks_in):
    """Return the exact minimum cover size, or -1 when impossible."""
    full = (1 << universe) - 1
    union = 0
    for mask in masks_in:
        union |= mask
    if union != full:
        return -1

    unique = list({mask for mask in masks_in if mask})
    unique.sort(key=int.bit_count, reverse=True)
    masks = []
    sizes = []
    for mask in unique:
        size = mask.bit_count()
        if any(size < other_size and mask & ~other == 0
               for other, other_size in zip(masks, sizes)):
            continue
        masks.append(mask)
        sizes.append(size)
    count = len(masks)

    conflict = [0] * universe
    degree = [0] * universe
    by_element = [[] for _ in range(universe)]
    packed_gain = [0] * universe  # byte i set when element is in subset i
    for index, mask in enumerate(masks):
        rest = mask
        while rest:
            low = rest & -rest
            element = low.bit_length() - 1
            conflict[element] |= mask
            degree[element] += 1
            by_element[element].append(index)
            packed_gain[element] |= 1 << (8 * index)
            rest ^= low
    order = sorted(range(universe), key=degree.__getitem__)
    bits = [1 << element for element in range(universe)]

    def greedy(element_weight):
        uncovered = full
        chosen = []
        while uncovered:
            best_index = 0
            best_score = -1.0
            for index, mask in enumerate(masks):
                gain = mask & uncovered
                if element_weight is None:
                    score = gain.bit_count()
                else:
                    score = 0.0
                    while gain:
                        low = gain & -gain
                        score += element_weight[low.bit_length() - 1]
                        gain ^= low
                if score > best_score:
                    best_score = score
                    best_index = index
            chosen.append(best_index)
            uncovered &= ~masks[best_index]
        return chosen

    def improve(chosen):
        chosen = list(chosen)
        while True:
            done = False
            for dropped in chosen:
                rest = 0
                for index in chosen:
                    if index != dropped:
                        rest |= masks[index]
                if rest == full:
                    chosen.remove(dropped)
                    done = True
                    break
            if done:
                continue
            for first, second in itertools.combinations(chosen, 2):
                rest = 0
                for index in chosen:
                    if index != first and index != second:
                        rest |= masks[index]
                needed = full & ~rest
                for index, mask in enumerate(masks):
                    if index != first and index != second \
                            and mask & needed == needed:
                        chosen.remove(first)
                        chosen.remove(second)
                        chosen.append(index)
                        done = True
                        break
                if done:
                    break
            if not done:
                return chosen

    rarity = [1.0 / degree[element] for element in range(universe)]
    upper = min(len(improve(greedy(None))), len(improve(greedy(rarity))))

    total = 0
    lower = 0
    for size in sizes:
        total += size
        lower += 1
        if total >= universe:
            break
    remaining = full
    packed = 0
    for element in order:
        if remaining & bits[element]:
            packed += 1
            remaining &= ~conflict[element]
    lower = max(lower, packed)
    if lower >= upper:
        return upper

    # Dual weights: start from a rarity-balanced assignment, then raise
    # each element's weight until a subset containing it becomes tight,
    # cycling through the elements rarest first.
    weight = [1.0 / math.sqrt(degree[element]) for element in range(universe)]
    load = [0.0] * count
    for index, mask in enumerate(masks):
        rest = mask
        while rest:
            low = rest & -rest
            load[index] += weight[low.bit_length() - 1]
            rest ^= low
    peak = max(load)
    if peak > 1.0:
        weight = [value / peak for value in weight]
        load = [value / peak for value in load]
    for _ in range(20):
        raised = 0.0
        for element in order:
            slack = min(1.0 - load[index] for index in by_element[element])
            if slack > 1e-12:
                weight[element] += slack
                raised += slack
                for index in by_element[element]:
                    load[index] += slack
        if raised < 1e-10:
            break
    weight_total = sum(weight)
    lower = max(lower, math.ceil(weight_total - 1e-9))
    if lower >= upper:
        return upper

    gains_packed = 0
    for index, size in enumerate(sizes):
        gains_packed |= size << (8 * index)
    failed = {}

    def search(uncovered, room, gains_state, weight_left):
        if not uncovered:
            return True
        if failed.get(uncovered, -1) >= room:
            return False
        uncovered_count = uncovered.bit_count()
        gains = gains_state.to_bytes(count, "little")
        top = heapq.nlargest(room, gains)
        top_sum = sum(top)
        if top_sum < uncovered_count:
            failed[uncovered] = room
            return False
        if top[0] == uncovered_count:
            return True
        if weight_left > room + 1e-9:
            failed[uncovered] = room
            return False
        remaining = uncovered
        packed = 0
        for element in order:
            if remaining & bits[element]:
                packed += 1
                if packed > room:
                    failed[uncovered] = room
                    return False
                remaining &= ~conflict[element]
                if not remaining:
                    break
        for element in order:
            if uncovered & bits[element]:
                break
        candidates = sorted(by_element[element],
                              key=gains.__getitem__, reverse=True)
        # A chosen subset must gain enough, and cover enough weight, that
        # the subsets after it can still finish.
        gain_need = uncovered_count - (top_sum - top[-1])
        weight_need = weight_left - (room - 1)
        for index in candidates:
            if gains[index] < gain_need:
                continue
            mask = masks[index]
            covered = mask & uncovered
            gain_drop = 0
            weight_drop = 0.0
            rest = covered
            while rest:
                low = rest & -rest
                covered_element = low.bit_length() - 1
                gain_drop += packed_gain[covered_element]
                weight_drop += weight[covered_element]
                rest ^= low
            if weight_drop < weight_need - 1e-9:
                continue
            if room == 2:
                rest_count = uncovered_count - gains[index]
                if rest_count == 0 or max(
                        (gains_state - gain_drop).to_bytes(count, "little")
                ) >= rest_count:
                    return True
                continue
            if search(uncovered & ~mask, room - 1,
                      gains_state - gain_drop, weight_left - weight_drop):
                return True
        if failed.get(uncovered, -1) < room:
            failed[uncovered] = room
        return False

    for target in range(lower, upper):
        if search(full, target, gains_packed, weight_total):
            return target
    return upper


def solve_batch(data):
    numbers = list(map(int, data.split()))
    if not numbers:
        return b""
    pos = 1
    answers = []
    for _ in range(numbers[0]):
        universe = numbers[pos]
        subset_count = numbers[pos + 1]
        pos += 2
        masks = []
        for _ in range(subset_count):
            size = numbers[pos]
            pos += 1
            mask = 0
            for element in numbers[pos:pos + size]:
                mask |= 1 << element
            pos += size
            masks.append(mask)
        answers.append(str(solve_one(universe, masks)))
    return ("\n".join(answers) + "\n").encode()


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = [name for name in os.listdir(input_dir)
                 if name.endswith(".in")]
    except OSError:
        names = []
    if not names:
        # Local use only: the graders always mount one input file.
        sys.stdout.buffer.write(solve_batch(sys.stdin.buffer.read()))
        return
    for name in names:
        with open(os.path.join(input_dir, name), "rb") as handle:
            result = solve_batch(handle.read())
        os.makedirs(output_dir, exist_ok=True)
        with open(os.path.join(output_dir, name[:-3] + ".out"), "wb") as handle:
            handle.write(result)


if __name__ == "__main__":
    main()
