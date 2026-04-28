"""Python reference solution for Valid Palindrome."""


def isPalindrome(s: str) -> bool:
    """
    Check if a string is a palindrome after removing non-alphanumeric characters.

    Args:
        s: Input string

    Returns:
        True if palindrome, False otherwise
    """
    # Filter alphanumeric and convert to lowercase
    filtered = "".join(c.lower() for c in s if c.isalnum())

    # Check if it's a palindrome
    return filtered == filtered[::-1]
