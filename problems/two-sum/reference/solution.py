"""Python reference solution for Two Sum."""


def twoSum(nums: list[int], target: int) -> list[int]:
    """
    Find the indices of two numbers that add up to the target.

    Uses a hash map to achieve O(n) time complexity.

    Args:
        nums: List of integers
        target: Target sum

    Returns:
        List of two indices [i, j] where nums[i] + nums[j] == target
    """
    seen = {}

    for i, num in enumerate(nums):
        complement = target - num

        if complement in seen:
            return [seen[complement], i]

        seen[num] = i

    # This should never be reached if input is guaranteed to have a solution
    return []
