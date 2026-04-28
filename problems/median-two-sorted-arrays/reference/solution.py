"""Python reference solution for Median of Two Sorted Arrays."""


def findMedianSortedArrays(nums1: list[int], nums2: list[int]) -> float:
    """
    Find the median of two sorted arrays.

    Args:
        nums1: First sorted array
        nums2: Second sorted array

    Returns:
        Median of the two sorted arrays
    """
    if len(nums1) > len(nums2):
        nums1, nums2 = nums2, nums1

    low, high = 0, len(nums1)
    total_len = len(nums1) + len(nums2)

    while low <= high:
        cut1 = (low + high) // 2
        cut2 = (total_len + 1) // 2 - cut1

        left1 = float("-inf") if cut1 == 0 else nums1[cut1 - 1]
        left2 = float("-inf") if cut2 == 0 else nums2[cut2 - 1]
        right1 = float("inf") if cut1 == len(nums1) else nums1[cut1]
        right2 = float("inf") if cut2 == len(nums2) else nums2[cut2]

        if left1 <= right2 and left2 <= right1:
            if total_len % 2 == 0:
                return (max(left1, left2) + min(right1, right2)) / 2.0
            else:
                return float(max(left1, left2))

        elif left1 > right2:
            high = cut1 - 1
        else:
            low = cut1 + 1

    return -1.0  # Should never reach here if inputs are valid
