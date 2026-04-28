# Two Sum

## Difficulty
Easy

## Problem Statement

Given an array of integers `nums` and an integer `target`, return the indices of the two numbers that add up to the target.

You may assume that each input has exactly one solution, and you may not use the same element twice. The indices can be returned in any order.

## Constraints
- `2 <= nums.length <= 10^4`
- `-10^9 <= nums[i] <= 10^9`
- `-10^9 <= target <= 10^9`
- Only one valid answer exists.

## Examples

### Example 1
**Input:**
```
nums = [2, 7, 11, 15]
target = 9
```

**Output:**
```
[0, 1]
```

**Explanation:** nums[0] + nums[1] = 2 + 7 = 9

### Example 2
**Input:**
```
nums = [3, 2, 4]
target = 6
```

**Output:**
```
[1, 2]
```

**Explanation:** nums[1] + nums[2] = 2 + 4 = 6

### Example 3
**Input:**
```
nums = [3, 3]
target = 6
```

**Output:**
```
[0, 1]
```

## Solution Approach

A hash map (or dictionary) is optimal:
1. Iterate through the array once
2. For each number, check if `target - num` exists in the hash map
3. Store each number and its index in the hash map
4. Time complexity: O(n), Space complexity: O(n)

A brute force approach using two nested loops would be O(n²).
