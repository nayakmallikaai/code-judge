# Valid Palindrome

## Difficulty
Easy

## Problem Statement

A phrase is a **palindrome** if, after converting all uppercase letters into lowercase letters and removing all non-alphanumeric characters, it reads the same forward and backward. Alphanumeric characters include letters and numbers.

Given a string `s`, return `true` if it is a palindrome, or `false` otherwise.

## Constraints
- `1 <= s.length <= 2 * 10^5`
- `s` consists of printable ASCII characters.

## Examples

### Example 1
**Input:**
```
s = "A man, a plan, a canal: Panama"
```
**Output:**
```
true
```
**Explanation:** After removing non-alphanumeric characters and converting to lowercase: "amanaplanacanalpanama" which is a palindrome.

### Example 2
**Input:**
```
s = "race a car"
```
**Output:**
```
false
```
**Explanation:** After removing non-alphanumeric characters and converting to lowercase: "raceacar" which is not a palindrome.

### Example 3
**Input:**
```
s = " "
```
**Output:**
```
true
```
**Explanation:** After removing non-alphanumeric characters: "" which is a palindrome.

## Solution Approach

Use two pointers approach:
1. Filter the string to keep only alphanumeric characters (convert to lowercase)
2. Use two pointers from both ends moving inward
3. Compare characters at each pointer position
4. Time complexity: O(n), Space complexity: O(1) if done in-place, O(n) if filtering first
