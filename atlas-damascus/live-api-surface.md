# Damascus Live Surface Reference

Pinned ref: `origin/master` @ `53708dad34382baf08f11e374ce8cfc3a757be24` (`53708da`)

## Stage Skills (skills/*/SKILL.md)
   218 skills/adversarial-review-loop/SKILL.md
   153 skills/anvil/SKILL.md
   205 skills/bdd-tdd-execution/SKILL.md
   210 skills/code-review-loop/SKILL.md
   170 skills/forge/SKILL.md
   210 skills/hone/SKILL.md
   170 skills/prd-authoring/SKILL.md
   205 skills/quench/SKILL.md
   180 skills/smithy/SKILL.md
   180 skills/spdd-pipeline/SKILL.md
   153 skills/speckit-decomposition/SKILL.md
   218 skills/temper/SKILL.md
  2272 total

## Skill Aliases (symlinks)
skills/adversarial-review-loop -> temper
skills/bdd-tdd-execution -> quench
skills/code-review-loop -> hone
skills/prd-authoring -> forge
skills/spdd-pipeline -> smithy
skills/speckit-decomposition -> anvil

## Dispatch Agents (agents/*.md)
   99 agents/bdd-scenario-writer.md
   99 agents/fastapi-implementer.md
   49 agents/hone-critic.md
   81 agents/labcoat.md
   77 agents/playwright-e2e-tester.md
   45 agents/review-judge.md
  104 agents/tdd-test-generator.md
   53 agents/temper-critic.md
  607 total

## CLI Gate Commands (scripts/damascus-*)
scripts/damascus-agent-run
scripts/damascus-bdd-check
scripts/damascus-hook-guard
scripts/damascus-proof-coverage
scripts/damascus-revert-proof
scripts/damascus-test-lock
scripts/damascus-upgrade-consumers

## Local Woodpecker CI (.woodpecker/)
.gitleaks.toml

.woodpecker/:
ci.yml
run-ci.sh
security.yml

## Vendored Submodules
vendor/superpowers: v7.0.2 (22f0b46)
vendor/spec-kit: v1.4.8 (4ffb98d9)

## Sphinx Docs & Assets (docs/)
docs/architecture.md
docs/assets/hero.png
docs/assets/hero-subject.txt
docs/assets/pipeline-map.png
docs/assets/README.md
docs/conf.py
docs/_ext/damascus_sources.py
docs/index.md
docs/maintaining.md
docs/production-readiness.md
docs/README.md
docs/reference.md
docs/requirements.txt

## Worked Example (examples/cart-discounts/)
examples/cart-discounts/.damascus/experience.md
examples/cart-discounts/.prd/001_cart-discount-codes.md
examples/cart-discounts/specs/001-cart-discount-codes/code-review.md
examples/cart-discounts/specs/001-cart-discount-codes/plan.md
examples/cart-discounts/specs/001-cart-discount-codes/quench-log.md
examples/cart-discounts/specs/001-cart-discount-codes/review.md
examples/cart-discounts/specs/001-cart-discount-codes/smithy-log.md
examples/cart-discounts/specs/001-cart-discount-codes/spec.md
examples/cart-discounts/specs/001-cart-discount-codes/tasks.md
