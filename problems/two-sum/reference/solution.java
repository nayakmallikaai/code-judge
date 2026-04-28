import java.util.HashMap;
import java.util.Map;

/**
 * Java reference solution for Two Sum.
 */
class Solution {
    /**
     * Find the indices of two numbers that add up to the target.
     *
     * Uses a HashMap to achieve O(n) time complexity.
     *
     * @param nums   Array of integers
     * @param target Target sum
     * @return Array of two indices [i, j] where nums[i] + nums[j] == target
     */
    public int[] twoSum(int[] nums, int target) {
        Map<Integer, Integer> seen = new HashMap<>();

        for (int i = 0; i < nums.length; i++) {
            int num = nums[i];
            int complement = target - num;

            if (seen.containsKey(complement)) {
                return new int[]{seen.get(complement), i};
            }

            seen.put(num, i);
        }

        // This should never be reached if input is guaranteed to have a solution
        return new int[]{};
    }
}
