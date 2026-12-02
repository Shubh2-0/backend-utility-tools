"""Read-only search for fresh, unclaimed Java/Spring/Kafka/Redis issues in curated repos."""

from github_client import get_github_token, search_github_issues

CURATED_REPOS = [
    "spring-projects/spring-boot",
    "spring-projects/spring-framework",
    "strimzi/strimzi-kafka-operator",
    "resilience4j/resilience4j",
    "apache/rocketmq",
    "hibernate/hibernate-orm",
    "redisson/redisson",
    "johanhaleby/occurrent",
]

MAX_COMMENTS = 5


def main():
    """Search curated Java backend repositories in one batched query and print unclaimed issues."""
    token = get_github_token()
    print("Searching fresh unclaimed Java / Spring Boot / Kafka / Redis issues...\n")

    repo_filters = " ".join(f"repo:{repo}" for repo in CURATED_REPOS)
    query = f"{repo_filters} is:issue is:open no:assignee -linked:pr -author:app/dependabot -author:app/renovate"
    try:
        raw_items = search_github_issues(query, token=token, per_page=30)
    except Exception as e:
        print(f"Error searching curated repos: {e}")
        return

    items = [item for item in raw_items if item.get("comments", 0) <= MAX_COMMENTS]
    for item in items[:15]:
        repo_url = item.get("repository_url", "")
        repo_name = "/".join(repo_url.split("/")[-2:])
        labels = ", ".join(lbl.get("name", "") for lbl in item.get("labels", []) if lbl.get("name")) or "none"
        print(f"- {repo_name}#{item.get('number')}: {item.get('title')}")
        print(f"  URL: {item.get('html_url')} | Labels: {labels} | Comments: {item.get('comments', 0)}\n")

    print(f"Total Candidate Unclaimed Issues Discovered: {len(items[:15])}")


if __name__ == "__main__":
    main()
