#!/usr/bin/env python3
"""
Test script to verify setup and generate evaluation summaries.
"""

import sys
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Check if API keys are configured
def check_api_keys():
    """Check which API keys are available."""
    available_keys = []

    if os.getenv("OPENAI_API_KEY"):
        available_keys.append("OpenAI")
    if os.getenv("ANTHROPIC_API_KEY"):
        available_keys.append("Anthropic")
    if os.getenv("GOOGLE_API_KEY"):
        available_keys.append("Google Gemini")

    return available_keys


def test_imports():
    """Test that all required imports work."""
    try:
        from langchain_openai import ChatOpenAI
        print("✅ langchain_openai")
    except ImportError as e:
        print(f"❌ langchain_openai: {e}")

    try:
        from langchain_anthropic import ChatAnthropic
        print("✅ langchain_anthropic")
    except ImportError as e:
        print(f"❌ langchain_anthropic: {e}")

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
        print("✅ langchain_google_genai")
    except ImportError as e:
        print(f"❌ langchain_google_genai: {e}")

    try:
        from summarizer import CallSummarizer, SummaryValidator
        print("✅ summarizer module")
    except ImportError as e:
        print(f"❌ summarizer module: {e}")


def test_single_example():
    """Test summarization on a single training example."""
    from summarizer import CallSummarizer, SummaryValidator

    # Try to use OpenAI if available
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("\n❌ OPENAI_API_KEY not configured. Set it in .env file.")
        print("   See .env.example for guidance.")
        return

    from langchain_openai import ChatOpenAI

    print("\n🔬 Testing on good-1 example...")

    transcript_path = Path("dataset/bb-hiring-call-summary/examples/good-1-transcript.txt")
    reference_path = Path("dataset/bb-hiring-call-summary/examples/good-1-summary.txt")

    if not transcript_path.exists():
        print(f"❌ Transcript not found: {transcript_path}")
        return

    # Read transcript
    with open(transcript_path, "r", encoding="utf-8") as f:
        transcript = f.read()

    # Read reference
    with open(reference_path, "r", encoding="utf-8") as f:
        reference = f.read()

    print("✅ Files loaded")

    # Generate summary
    print("⏳ Generating summary (this may take 30-60 seconds)...")

    model = ChatOpenAI(model="gpt-4o", temperature=0.3)
    summarizer = CallSummarizer(model)

    try:
        generated = summarizer.summarize(transcript)
        print("✅ Summary generated")
    except Exception as e:
        print(f"❌ Error generating summary: {e}")
        return

    # Validate
    validator = SummaryValidator(generated)
    is_valid, issues = validator.validate()

    print(f"\n📋 Generated Summary:")
    print("-" * 60)
    print(generated[:500] + "..." if len(generated) > 500 else generated)
    print("-" * 60)

    print(f"\n✅ Validation: {'PASS' if is_valid else 'FAIL'}")
    if issues:
        print("Issues:")
        for issue in issues:
            print(f"  • {issue}")

    # Compare with reference
    print(f"\n📊 Comparison with Reference:")
    print(f"  Generated length: {len(generated)}/1500 chars")
    print(f"  Reference length: {len(reference)} chars")

    from summarizer import ExampleComparator
    comparator = ExampleComparator()
    similarity = comparator.similarity_score(generated, reference)
    print(f"  Similarity score: {similarity:.2%}")

    # Show reference
    print(f"\n📚 Reference Summary:")
    print("-" * 60)
    print(reference[:500] + "..." if len(reference) > 500 else reference)
    print("-" * 60)


def main():
    """Main test function."""
    print("\n" + "=" * 60)
    print("🧪 Brightbeam Test Suite")
    print("=" * 60)

    # Check API keys
    print("\n🔐 API Keys Configuration:")
    available = check_api_keys()
    if available:
        print(f"  Available: {', '.join(available)}")
    else:
        print("  ⚠️  No API keys found. Configure in .env file.")

    # Test imports
    print("\n📦 Checking imports:")
    test_imports()

    # Test on example
    if "OpenAI" in available:
        test_single_example()
    else:
        print("\n⏭️  Skipping example test (OpenAI not configured)")

    print("\n" + "=" * 60)
    print("✨ Test complete!")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
