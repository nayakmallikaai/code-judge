/**
 * Java reference solution for Valid Palindrome.
 */
class Solution {
    /**
     * Check if a string is a palindrome after removing non-alphanumeric characters.
     *
     * @param s Input string
     * @return True if palindrome, False otherwise
     */
    public boolean isPalindrome(String s) {
        StringBuilder filtered = new StringBuilder();

        for (char c : s.toCharArray()) {
            if (Character.isLetterOrDigit(c)) {
                filtered.append(Character.toLowerCase(c));
            }
        }

        String f = filtered.toString();
        int left = 0, right = f.length() - 1;

        while (left < right) {
            if (f.charAt(left) != f.charAt(right)) {
                return false;
            }
            left++;
            right--;
        }

        return true;
    }
}
