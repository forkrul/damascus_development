Feature: Historical PRD Costing and Timeline Estimation (assay)
  As a Damascus developer using SPDD
  I want to harvest historical GitHub PR timelines and local harness token logs
  So that tempered specs and PRDs emit offline P25/P50/P80 timeline and 3-lens cost estimates when configured per user.

  Scenario: Incremental GitHub history sync and status reporting
    Given an initialized local costing database with private org PR timelines
    When I inspect the local status offline
    Then the status output reports timeline count, token count, and 0600 database permissions

  Scenario: Local harness token log ingestion without prompt retention
    Given local Claude, Antigravity, OpenCode, and DGX Spark session logs
    When I run local log ingestion offline
    Then sessions are hashed, joined deterministically to PRs, and zero prompt text is stored

  Scenario: Offline PRD and tempered-spec estimation with sparse token degradation
    Given a timeline-only database with fewer than 3 token-verified PRs
    When I estimate a target PRD offline
    Then the report emits timeline P25/P50/P80 bands and marks token costs as uncalibrated

  Scenario: 3-lens pricing matrix across API, stacked subscriptions, and local hardware
    Given a calibrated database and a pricing config with stacked multi-seat subscriptions
    When I estimate a tempered spec triplet
    Then the 5-row comparison matrix shows API, subscription burn share, and DGX Spark wall-clock and kWh metrics

  Scenario: Temper A++ exit hook, Smithy handoff, and Damascus installer integration
    Given a consumer repository with Damascus installed
    When the installer verifies links and temper finishes at A++
    Then assay and prd-cost-estimate links are healthy, cost-estimate.md is written, and smithy surfaces the estimate

  Scenario: Verification vs. rework churn telemetry with evidence-only stage attribution
    Given local harness logs with explicit SPDD stage signals and a repository with SPDD trail artifacts
    When I ingest logs and run assay churn offline
    Then explicit sessions are stage-attributed without storing prompts, untagged sessions stay unknown, and trail churn metrics are reported
