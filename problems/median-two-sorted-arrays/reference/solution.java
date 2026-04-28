/**
 * Java reference solution for Median of Two Sorted Arrays.
 */
class Solution {
    /**
     * Find the median of two sorted arrays.
     *
     * @param nums1 First sorted array
     * @param nums2 Second sorted array
     * @return Median of the two sorted arrays
     */
    public double findMedianSortedArrays(int[] nums1, int[] nums2) {
        if (nums1.length > nums2.length) {
            return findMedianSortedArrays(nums2, nums1);
        }

        int low = 0, high = nums1.length;
        int totalLen = nums1.length + nums2.length;

        while (low <= high) {
            int cut1 = (low + high) / 2;
            int cut2 = (totalLen + 1) / 2 - cut1;

            int left1 = (cut1 == 0) ? Integer.MIN_VALUE : nums1[cut1 - 1];
            int left2 = (cut2 == 0) ? Integer.MIN_VALUE : nums2[cut2 - 1];
            int right1 = (cut1 == nums1.length) ? Integer.MAX_VALUE : nums1[cut1];
            int right2 = (cut2 == nums2.length) ? Integer.MAX_VALUE : nums2[cut2];

            if (left1 <= right2 && left2 <= right1) {
                if (totalLen % 2 == 0) {
                    return (Math.max(left1, left2) + Math.min(right1, right2)) / 2.0;
                } else {
                    return Math.max(left1, left2);
                }
            } else if (left1 > right2) {
                high = cut1 - 1;
            } else {
                low = cut1 + 1;
            }
        }

        return -1.0;
    }
}
