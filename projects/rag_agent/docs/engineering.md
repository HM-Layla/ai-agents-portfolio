# Helio Cloud Engineering Handbook

## On-call
Each engineer is on call one week every 6 weeks. Sev-1 incidents must be acknowledged within 5 minutes and get a public status page update within 15 minutes.

## Code review
Every pull request needs one approval from a code owner. Pull requests touching billing or authentication need two approvals, one of them from the security team.

## Deployments
Production deploys happen through the Launchpad pipeline. Deploys are frozen on Fridays after 3 pm CET and during the last two weeks of December.

## Postmortems
A blameless postmortem is required for every Sev-1 and Sev-2 incident and must be published within 5 business days.
