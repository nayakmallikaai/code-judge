# Longest Substring Without Repeating Characters

## Difficulty
Medium

## Problem Statement

Given a string `s`, find the length of the **longest substring** without repeating characters.

## Constraints
- `0 <= s.length <= 5 * 10^4`
- `s` consists of English letters, digits, symbols and spaces.

## Examples

### Example 1
**Input:**
```
s = "abcabcbb"
```
**Output:**
```
3
```
**Explanation:** The answer is "abc" with the length of 3.

### Example 2
**Input:**
```
s = "bbbbb"
```
**Output:**
```
1
```
**Explanation:** The answer is "b" with the length of 1.

### Example 3
**Input:**
```
s = "pwwkew"
```
**Output:**
```
3
```
**Explanation:** The answer is "wke" with the length of 3.

## Solution Approach

Use a sliding window with hash set:
1. Maintain a set of characters in the current window
2. Use two pointers (left and right) to create a sliding window
3. Expand right pointer and add characters to set
4. If character exists in set, shrink from left until duplicate is removed
5. Track maximum window size
6. Time complexity: O(n), Space complexity: O(min(m, n)) where m is charset size
