"""
Evaluation Dataset Creation Module
Creates and manages evaluation datasets in Langfuse.
"""

import os
import logging
from dotenv import load_dotenv
from langfuse import Langfuse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

DATASET_NAME = "product_manual"


def get_langfuse_client() -> Langfuse:
    """
    Initialize Langfuse client using environment variables.
    """
    secret_key = os.getenv("LANGFUSE_SECRET_KEY")
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
    host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    if not secret_key or not public_key:
        raise ValueError(
            "LANGFUSE_SECRET_KEY and LANGFUSE_PUBLIC_KEY must be set in the environment"
        )

    return Langfuse(secret_key=secret_key, public_key=public_key, host=host)


def create_dataset(langfuse: Langfuse, dataset_name: str):
    """
    Create an evaluation dataset for the RAG system.
    """
    dataset = langfuse.create_dataset(
        name=dataset_name,
        description=(
            "Evaluation dataset for the CloudSync Pro Product Manual RAG system, "
            "covering installation, account/auth, sync, sharing, security, storage "
            "plans, mobile, and troubleshooting questions."
        ),
        metadata={
            "sprint": "C3-S09",
            "type": "product_manual_qa",
            "version": "1.0",
            "knowledge_base": "product_manual",
        },
    )
    logger.info(f"✓ Created dataset '{dataset_name}'")
    return dataset


def add_items(langfuse: Langfuse, dataset_name: str):
    """
    Add test cases to the dataset.
    """
    test_cases = [
        # ---- Easy (3) ----
        {
            "input": "What operating systems does CloudSync Pro support?",
            "expected": (
                "CloudSync Pro supports Windows 10 or later, macOS 10.15 or later, "
                "and Linux distributions based on Ubuntu 18.04 or newer. Mobile apps "
                "support iOS 13.0 or later and Android 8.0 or later."
            ),
            "category": "installation",
            "difficulty": "easy",
            "manual_section": "1.1 System Requirements",
        },
        {
            "input": "How much cloud storage does the Free plan include?",
            "expected": "The Free plan includes 5GB of cloud storage.",
            "category": "pricing",
            "difficulty": "easy",
            "manual_section": "6.1 Free Plan Features",
        },
        {
            "input": "What encryption standard does CloudSync Pro use for end-to-end encryption?",
            "expected": "CloudSync Pro uses AES-256 encryption for end-to-end encryption (E2EE).",
            "category": "security",
            "difficulty": "easy",
            "manual_section": "5.1 End-to-End Encryption",
        },
        # ---- Medium (4) ----
        {
            "input": "How do I set up two-factor authentication in CloudSync Pro?",
            "expected": (
                "Users can enable 2FA using an authenticator app (Google Authenticator, "
                "Microsoft Authenticator, or Authy) by scanning a QR code and entering the "
                "verification code, or by using SMS-based 2FA as a less secure alternative."
            ),
            "category": "authentication",
            "difficulty": "medium",
            "manual_section": "2.2 Two-Factor Authentication Setup",
        },
        {
            "input": "What happens when the same file is modified on two devices at the same time?",
            "expected": (
                "CloudSync Pro automatically creates conflict copies with timestamps and "
                "device names appended, notifies the user, and lets them choose which "
                "version to keep, merge changes manually, or keep both versions."
            ),
            "category": "synchronization",
            "difficulty": "medium",
            "manual_section": "3.3 Conflict Resolution",
        },
        {
            "input": "How many days of version history does the Personal Pro plan include?",
            "expected": "The Personal Pro plan includes 90 days of version history.",
            "category": "storage",
            "difficulty": "medium",
            "manual_section": "6.2 Personal Pro Plan",
        },
        {
            "input": "What support channels are available to Business plan customers?",
            "expected": (
                "Business plan customers can use 24/7 in-app chat support, email support "
                "with a 4-hour response time, phone support, and community forums."
            ),
            "category": "support",
            "difficulty": "medium",
            "manual_section": "9.3 Support Channels",
        },
        # ---- Hard (3) ----
        {
            "input": (
                "A user loses access to their 2FA device. What are their account "
                "recovery options and how long does each take?"
            ),
            "expected": (
                "Users can recover accounts via email verification, security questions, "
                "or by contacting support. Email-based recovery is instant, while "
                "support-assisted recovery takes 24-48 hours. Users should keep recovery "
                "codes stored safely in case they lose access to their 2FA device."
            ),
            "category": "authentication",
            "difficulty": "hard",
            "manual_section": "2.3 Account Recovery Options",
            "edge_case": (
                "Requires connecting 2FA device loss to the separate account-recovery "
                "section rather than the 2FA setup section."
            ),
        },
        {
            "input": "A Free plan user wants to restore a file version from 60 days ago. Is this possible?",
            "expected": (
                "No. The Free plan only retains 30 days of version history, so a file "
                "version from 60 days ago would not be recoverable; only Personal Pro "
                "(90 days) or Enterprise (unlimited) plans retain history that far back."
            ),
            "category": "storage",
            "difficulty": "hard",
            "manual_section": "4.4 Version History and File Recovery",
            "edge_case": (
                "Tests whether the model applies the Free-plan-specific 30-day retention "
                "limit instead of the general 90-day figure mentioned elsewhere for paid plans."
            ),
        },
        {
            "input": (
                "How does delta synchronization interact with scheduled bandwidth limits "
                "when a large file is edited on multiple devices?"
            ),
            "expected": (
                "Delta synchronization only transfers the changed portions of a file "
                "rather than the entire file, reducing the data that needs to move; "
                "scheduled bandwidth limits then cap the upload/download speed available "
                "for that already-reduced transfer during the specified hours."
            ),
            "category": "synchronization",
            "difficulty": "hard",
            "manual_section": "3.2 Real-Time Synchronization / 3.4 Bandwidth Management",
            "edge_case": (
                "Requires synthesizing information from two separate subsections that are "
                "not directly cross-referenced in the manual."
            ),
        },
    ]

    for tc in test_cases:
        metadata = {
            "category": tc["category"],
            "difficulty": tc["difficulty"],
            "manual_section": tc["manual_section"],
            "source": "product_manual",
        }
        if "edge_case" in tc:
            metadata["edge_case"] = tc["edge_case"]

        langfuse.create_dataset_item(
            dataset_name=dataset_name,
            input=tc["input"],
            expected_output=tc["expected"],
            metadata=metadata,
        )

    logger.info(f"✓ Added {len(test_cases)} items to dataset '{dataset_name}'")
    return test_cases


def main():
    """
    Main function to create the evaluation dataset.
    """
    langfuse = get_langfuse_client()
    create_dataset(langfuse, DATASET_NAME)
    test_cases = add_items(langfuse, DATASET_NAME)
    langfuse.flush()

    easy = sum(1 for tc in test_cases if tc["difficulty"] == "easy")
    medium = sum(1 for tc in test_cases if tc["difficulty"] == "medium")
    hard = sum(1 for tc in test_cases if tc["difficulty"] == "hard")

    print("\n" + "=" * 60)
    print(f"Dataset '{DATASET_NAME}' created successfully")
    print(f"Total questions: {len(test_cases)}")
    print(f"  Easy:   {easy}")
    print(f"  Medium: {medium}")
    print(f"  Hard:   {hard}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
