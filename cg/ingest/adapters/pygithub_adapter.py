from __future__ import annotations

from typing import Iterable

from github import Auth, Github
from github.GithubException import GithubException, RateLimitExceededException, UnknownObjectException

from ...exceptions import NetworkError, NotFound, RateLimited


def _wrap(fn):
    def inner(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except RateLimitExceededException as e:
            retry = None
            try:
                retry = int(e.headers.get("retry-after")) if e.headers else None
            except Exception:
                retry = None
            raise RateLimited(retry_after=retry) from e
        except UnknownObjectException as e:
            raise NotFound(resource=str(e)) from e
        except GithubException as e:
            raise NetworkError(cause=e) from e
    return inner


class PyGithubAdapter:
    """Thin wrapper that converts PyGithub objects to plain dicts and exceptions to domain types."""

    def __init__(self, token: str):
        self._gh = Github(auth=Auth.Token(token), per_page=100)

    def _repo(self, repo: str):
        return self._gh.get_repo(repo)

    @_wrap
    def list_org_members(self, org: str) -> list[dict]:
        org_obj = self._gh.get_organization(org)
        return [{"login": m.login, "id": m.id} for m in org_obj.get_members()]

    @_wrap
    def list_repo_labels(self, repo: str) -> list[dict]:
        return [{"name": label.name, "description": label.description} for label in self._repo(repo).get_labels()]

    @_wrap
    def list_issues(self, repo: str, state: str = "all", max_count: int | None = None) -> Iterable[dict]:
        r = self._repo(repo)
        count = 0
        for issue in r.get_issues(state=state, sort="created", direction="asc"):
            if issue.pull_request is not None:
                continue
            yield self._issue_to_dict(issue)
            count += 1
            if max_count is not None and count >= max_count:
                break

    @staticmethod
    def _user_dict(u) -> dict | None:
        if u is None:
            return None
        return {"login": u.login, "type": getattr(u, "type", "User"), "id": u.id}

    def _issue_to_dict(self, issue) -> dict:
        return {
            "number": issue.number,
            "id": issue.id,
            "title": issue.title,
            "body": issue.body or "",
            "state": issue.state,
            "state_reason": getattr(issue, "state_reason", None),
            "user": self._user_dict(issue.user),
            "labels": [{"name": label.name} for label in issue.labels],
            "created_at": issue.created_at.isoformat() if issue.created_at else None,
            "closed_at": issue.closed_at.isoformat() if issue.closed_at else None,
            "closed_by": self._user_dict(issue.closed_by),
        }

    @_wrap
    def get_comments(self, repo: str, issue_number: int) -> list[dict]:
        issue = self._repo(repo).get_issue(issue_number)
        return [
            {
                "id": c.id,
                "body": c.body or "",
                "user": self._user_dict(c.user),
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in issue.get_comments()
        ]

    @_wrap
    def get_issue_events(self, repo: str, issue_number: int) -> list[dict]:
        issue = self._repo(repo).get_issue(issue_number)
        out = []
        for ev in issue.get_events():
            out.append(
                {
                    "id": ev.id,
                    "event": ev.event,
                    "actor": self._user_dict(ev.actor),
                    "created_at": ev.created_at.isoformat() if ev.created_at else None,
                    "label": {"name": ev.label.name} if ev.label else None,
                    "assignee": self._user_dict(ev.assignee),
                    "commit_id": ev.commit_id,
                }
            )
        return out

    @_wrap
    def get_timeline(self, repo: str, issue_number: int) -> list[dict]:
        issue = self._repo(repo).get_issue(issue_number)
        out: list[dict] = []
        for item in issue.get_timeline():
            row = {
                "event": item.event,
                "actor": self._user_dict(getattr(item, "actor", None)),
                "created_at": item.created_at.isoformat() if getattr(item, "created_at", None) else None,
            }
            source = getattr(item, "source", None)
            if source is not None:
                issue_ref = getattr(source, "issue", None)
                if issue_ref is not None:
                    row["source_issue_number"] = getattr(issue_ref, "number", None)
                    row["source_is_pull_request"] = getattr(issue_ref, "pull_request", None) is not None
            row["state_reason"] = getattr(item, "state_reason", None)
            row["commit_id"] = getattr(item, "commit_id", None)
            label = getattr(item, "label", None)
            if label is not None:
                row["label"] = {"name": getattr(label, "name", None)}
            out.append(row)
        return out

    @_wrap
    def get_pr(self, repo: str, pr_number: int) -> dict:
        pr = self._repo(repo).get_pull(pr_number)
        return {
            "number": pr.number,
            "id": pr.id,
            "title": pr.title,
            "body": pr.body or "",
            "user": self._user_dict(pr.user),
            "created_at": pr.created_at.isoformat() if pr.created_at else None,
            "merged": pr.merged,
            "merged_by": self._user_dict(pr.merged_by) if pr.merged_by else None,
            "merged_at": pr.merged_at.isoformat() if pr.merged_at else None,
            "state": pr.state,
            "requested_reviewers": [self._user_dict(u) for u in pr.requested_reviewers or []],
        }

    @_wrap
    def get_pr_files(self, repo: str, pr_number: int) -> list[dict]:
        pr = self._repo(repo).get_pull(pr_number)
        return [{"filename": f.filename, "status": f.status} for f in pr.get_files()]

    @_wrap
    def get_pr_reviews(self, repo: str, pr_number: int) -> list[dict]:
        pr = self._repo(repo).get_pull(pr_number)
        out = []
        for r in pr.get_reviews():
            out.append(
                {
                    "id": r.id,
                    "user": self._user_dict(r.user),
                    "state": r.state,  # APPROVED | CHANGES_REQUESTED | COMMENTED | DISMISSED | PENDING
                    "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
                    "body": r.body or "",
                }
            )
        return out

    @_wrap
    def get_pr_review_requests(self, repo: str, pr_number: int) -> list[dict]:
        # Review-request *events* live on the issue timeline; the PR endpoint returns the
        # currently-requested set only. The timeline-based events are the source of truth.
        pr = self._repo(repo).get_pull(pr_number)
        return [self._user_dict(u) for u in (pr.requested_reviewers or [])]

    @_wrap
    def get_user(self, login: str) -> dict:
        u = self._gh.get_user(login)
        return {"login": u.login, "type": u.type, "id": u.id}

    @_wrap
    def get_default_branch_tree(self, repo: str) -> list[str]:
        r = self._repo(repo)
        branch = r.default_branch
        sha = r.get_branch(branch).commit.sha
        tree = r.get_git_tree(sha, recursive=True)
        return [el.path for el in tree.tree if el.type == "blob"]
