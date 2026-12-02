# GitHub OSS Issue Radar (`github-outreach`)

Read-only open-source issue discovery tools for `Shubh2-0`.

## Why Follow/Unfollow Bots Were Retired
Automated follow/unfollow and mass-unstar scripts (`sync.py`, `turbo_growth_engine.py`, `hyper_follower_growth_engine.py`, `follower_sync_engine.py`, `fresh_java_growth_engine.py`, `fast_unfollow_to_50.py`, `unfollow_non_followers.py`, `unfollow_fast.ps1`, `auto_unstar_engine.py`) were removed because automated following/starring violates GitHub's Acceptable Use Policies (*Rank abuse / Inauthentic interactions*) and risks account flagging or suspension.

## Safe Read-Only Workflow
1. Run `python github-outreach/open_source_contributor.py` to discover unclaimed (`no:assignee -linked:pr`) Java, Spring Boot, Kafka, Redis and PostgreSQL issues and save a shortlist to `github-outreach/daily_digest.md`. Nothing is posted automatically to GitHub.
2. Run `python search_fresh_open_source_issues.py` to scan curated backend repositories (`spring-boot`, `spring-framework`, `strimzi-kafka-operator`, `resilience4j`, `rocketmq`, `hibernate-orm`, `redisson`, `occurrent`).
3. Inspect the codebase manually and submit real pull requests.
