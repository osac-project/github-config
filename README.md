# Open Sovereign AI Cloud Github configuration

This repository contains [OpenTofu] plan to manage the [osac-project] GitHub organization.


[osac-project]: https://github.com/osac-project
[opentofu]: https://opentofu.org/

## How does it work?

When a commit is pushed to the `main` branch (e.g., when a pull request merges), that triggers the `.github/workflows/apply.yaml` workflow. This workflow acquires necessary credentials from GithHub secrets and from the "Org Config Management" GitHub app, and then uses [OpenTofu] to apply the requested configuration.

## How do I...

### Add a new organization member?

1. Open `members.csv`
1. Add a new row of the form `<username>,<role>`, where `<role>` in almost all cases should be `member`.

### Add a new team?

1. Open `teams.csv`
1. Add a new row of the form `<team_name>,<description>,<privacy>,<contributor>,<maintainer>`, where `<privacy>` can be either `closed` (visible to all members of the organization) or `secret` (visible to organization owners and members of this team).
   Set `<contributor>` to `true` to give the team push access on every repository that uses `local.contributor_teams` in `repositories.tf` (the working group teams), or `false` otherwise.
   Set `<maintainer>` to `true` or `false` (see the next section); a team that is not explicitly authorized to approve changes is `false`.

### Where are the secrets of the apply workflow?

In the environment `tofu` of this repository (Settings, Environments), not in the repository secrets: `AWS_ACCESS_KEY_ID`,
`AWS_SECRET_ACCESS_KEY` and `CONFIG_APP_SECRET`. Only `main` may use the environment (`environments` of `repo_github_config`
in `repositories.tf`), so a workflow of another branch cannot read them. Do not add secrets to the repository itself.

### Who approves a change to this repository?

- Every pull request to the default branch needs an approval of `github-config-owners` (a team of one person, `team-members/github-config-owners.csv`): the ruleset `owner-review` in `repositories.tf`. The author of a pull request cannot approve it, and the team has one member, so a pull request written by that owner can only be merged by an organization admin, who bypasses the ruleset (the owner is one). Add a second person to `team-members/github-config-owners.csv` to change that.
- A pull request **merges by itself** once it has what it needs: the owner's approval, the team's approval for a team file, the other approvals and a green `pre-commit`. `.github/workflows/auto-merge.yaml` turns on GitHub's auto-merge for every pull request to the default branch that is not a draft, each time `pre-commit` has run for it (it runs when `pre-commit` ends, as a run of the default branch, so it adds no row to a pull request); GitHub merges it the moment the rules are met. A new commit drops the approvals (`dismiss_stale_reviews`), so nothing changes after it was reviewed. To keep a pull request from merging, make it a draft or request changes. The merge is made with the workflow's token, which starts no workflow, so `apply.yaml` follows on its schedule (every 4 hours) or by hand.
- A change to `team-members/<team>.csv` also needs an approval from that team (`CODEOWNERS`), so that a team decides who joins it. A team that is secret or has no access to this repository cannot be a code owner (`observability-wg`, `personas-wg`, `documentation-wg`, `org-admins`, `ci-duty`): its file has no rule and needs only the owners' approval.
- When you add a team to `teams.csv` with `contributor` set to `true` and a `closed` privacy, add a line for its file to `CODEOWNERS` (`/team-members/<team>.csv @osac-project/<team>`).

### Let a team approve changes (be a maintainer)?

1. Open `teams.csv`
1. Set the `maintainer` column of the team to `true`.

The team then becomes a child of the `maintainers` team, whose members are everyone in those teams, and it inherits the push access that `maintainers` has on `osac`. A team joins only when it is explicitly authorized both to have that push access on `osac` and to approve changes there as a code owner; having write access to a repository is not enough on its own. The team must be visible (`closed`). Today they are the working-group (`wg-*`) teams.

The point of the team is `osac`'s CODEOWNERS: a follow-up change to that file will make `@osac-project/maintainers` the owner of every path that no other rule names, so that a person in one of these teams has to approve it and a bot (CodeRabbit included) never counts. Until that change is merged, the team is only created, and paths with no owner can still be approved by a bot.

**Notifications and review assignment.** A pull request that CODEOWNERS sends to `maintainers` requests the team, and every member of a working group may approve. GitHub notifies every member of a team that is requested for review, and its team notification setting does not change that (it only covers @mentions). The only switch is *review assignment* (Code review in the team's settings): GitHub assigns members and notifies only them. So that nobody is picked and nobody is broadcast to:

- `osac-ci-bot` is the only **direct** member of `maintainers` (`github_team_membership.maintainers_review_sink` in `teams.tf`). It approves nothing. Nobody else may be added to `maintainers` directly (its members are the working-group teams): a direct member would be assigned to pull requests, and the apply step fails when it finds one.
- Review assignment is on for `maintainers`: `LOAD_BALANCE`, one member, the team is not notified, and the members of the child teams are **left out** (`includeChildTeamMembers: false`), so the assignment always picks the bot. The pull request lists `maintainers` and `osac-ci-bot` as reviewers, and the bot's request stays pending (nothing waits for it). Approval is not affected: members of a child team count as members of `maintainers` for CODEOWNERS.
- The provider cannot set `includeChildTeamMembers` (and the team has no field to read it back), so `.github/workflows/apply.yaml` sets all of it with the GraphQL mutation `updateTeamReviewAssignment` after every apply, scheduled ones included. `github_team_settings.maintainers` is gone from the configuration (`removed` block, nothing destroyed).
- The teams that own a folder in CODEOWNERS (`wg-infra`, `wg-vmaas`, ...) are requested and notified as usual.

### Who can add people?

People are added to the organization and to teams in two ways only: a pull request to this
repository, or an organization admin. A team `maintainer` can add members by hand, so the
role `maintainer` is allowed in `team-members/*.csv` only for organization admins (the
`admin` rows of `members.csv`) and for the exceptions listed in `ci/check-team-roles.py`;
`pre-commit` checks it.

### Add an organization member to a team?

1. Open `team-members/<team>.csv`
1. Add a new line of the form `<username>,<role>`, where `<role>` is `member` (see above).

Which team? Teams follow the OSAC engineering roster:

- `wg-*`: one team per working group (for example `wg-core`, `wg-storage`, `wg-infra`).
  Working group teams have push access to the OSAC repositories.
- `contributors`: people who contribute but aren't in a working group. Same push access.
- `managers`, `architects`, `wg-leads`: role teams across all working groups. `managers`
  also has admin on the main repositories and ruleset bypass (see below).
- `ci-duty`: CI duty and merge assistance (see below).

### Give someone runner management or merge-queue bypass without making them an org owner?

Add them to the `ci-duty` team (`team-members/ci-duty.csv`). That team:

- Holds GitHub's predefined **CI/CD admin** organization role, granting management of
  org self-hosted runners and runner groups (plus Actions policies, secrets, variables,
  and usage metrics). See `organization.tf`.
- Can force-merge ("Merge without waiting for requirements to be met") on `osac`,
  `osac-test-infra` and `enhancement-proposals`: it is a ruleset bypass actor there
  (`ruleset_bypass_team_ids`), so its members can bypass the merge queue and required status
  checks, and on `osac` it may also bypass the required reviews (`pull_request_bypassers`).
  GitHub shows that checkbox only to someone who can bypass every rule on the branch. See
  `repositories.tf`.
- Holds GitHub's predefined **App manager** organization role, so its members can register
  and manage the GitHub Apps the organization owns (the OSAC CI app, for example). It does not
  let them install or uninstall an app, or list one in the Marketplace: an organization owner
  does that. See `organization.tf`.
- Has the `ci-maintainer` custom repository role on `osac` and `osac-test-infra`: write, plus
  management of the repository's Actions secrets, variables, environments, settings and
  runners, merge queue priority (jump the queue, solo merge), and bypass of branch
  protections (which GitHub needs in order to offer the force-merge checkbox). See
  `organization.tf`.

The `managers` team holds the narrower `runner-manager` role, admin on the main
repositories, and ruleset bypass on every repository with required status checks.

### Add a new repository?

1. Open `repositories.tf`
1. Add a new block of the form:

    ```
    module "repo_<repository_name_slug>" {
      source      = "./modules/common_repository"
      name        = "<repository_name>"
      description = "<repository_description"
    }
    ```

This will create a new repository with the following configuration:

- A repository with issues enabled and wikis and projects disabled
- Branch protection rules for the `main` branch requiring at least 1 approval for pull requests and restricting force pushes to members of the `org-admins` team
- A standard set of labels

See the [README file for the common_repository module][common_repository] for more information about customizing repository configuration (including how to make a repository private and how to add collaborators).

[common_repository]: ./modules/common_repository/

### Add a new label to all managed repositories?

1. Open `modules/common_repository/labels.csv`

2. Add a new line of the form `<name>,<color>,<description>`

Where `<repository_name_slug>` is `<repository_name>` transformed to be a valid identifier in most common languages: a single word consisting of only alphanumerics and underscores. So e.g. `github-config` would become `github_config`, and `.gitjub` would become something like `dotgithub` (`_github` would also work).

## Suggested local pre-commit checks

You should ensure that you run `tofu fmt` before submitting a pull request. The easiest way of doing this is by installing the `pre-commit` tool on your local system and then running `pre-commit install`. This will configure `.git/hooks/pre-commit` to run the `pre-commit` tool whenever you create a new commit. If there are formatting changes, this will abort the commit and apply the necessary changes to your files. You can then add the modified files and update the commit.

## Prerequisites for applying the configuration

In general, you won't need to do this: the configuration is applied when a pull request merges to the `main` branch. These instructions will be useful if is necessary to apply changes manually (this can happen, for example, if someone makes changes to the organization through the GitHub web UI rather than through this repository).

1. Ensure that you have either Terraform or OpenTofu installed. There are packages for both available on Fedora:

    ```
    dnf install opentofu
    ```

1. Acquire S3 credentials.

    OpenTofu maintains state information about the target infrastructure; you need this state in order to plan and apply the configuration. We store this information in the `osac-terraform-state` S3 bucket (`us-east-1`) in an OSAC-controlled AWS account. The bucket is versioned, and OpenTofu takes a lock on the state (`osac.tfstate.tflock`) while it plans or applies. You need appropriate AWS credentials in order for OpenTofu to access the cached state. These should be provided in the `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` environment variables.

1. Acquire GitHub credentials.

    In order to apply the configuration, OpenTofu needs administrative access to our organization. You will need a token with at least `admin:org` and `repo` privileges for the `osac-project` organization. This should be provided in the `GITHUB_TOKEN` environment variable.

## Additional documentation

- OpenTofu [introductory documentation](https://opentofu.org/docs/intro/).

- The OpenTofu [github provider](https://search.opentofu.org/provider/opentofu/github/v6.3.0).

  This includes documentation for most of the resource types used in this repository.
