# Median of Two Sorted Arrays

## Difficulty
Hard

## Problem Statement

Given two sorted arrays `nums1` and `nums2` of size `m` and `n` respectively, return **the median** of the two sorted arrays.

The overall run time complexity should be O(log (m+n)).

## Constraints
- `nums1.length == m`
- `nums2.length == n`
- `0 <= m <= 1000`
- `0 <= n <= 1000`
- `1 <= m + n <= 2000`
- `-10^6 <= nums1[i], nums2[j] <= 10^6`

## Examples

### Example 1
**Input:**
```
nums1 = [1,3], nums2 = [2]
```
**Output:**
```
2.00000
```
**Explanation:** merged array = [1,2,3] and median is 2.

### Example 2
**Input:**
```
nums1 = [1,2], nums2 = [3,4]
```
**Output:**
```
2.50000
```
**Explanation:** merged array = [1,2,3,4] and median is (2 + 3) / 2 = 2.5.

## Solution Approach

Use binary search on the shorter array:
1. Partition the two arrays such that the left half has (m+n+1)//2 elements
2. Ensure all elements on left <= all elements on right
3. Compute median based on whether total length is even or odd
4. Time complexity: O(log(min(m, n))), Space complexity: O(1)
