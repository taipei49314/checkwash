# Known issues for CheckWash 0.14.0

For a committed range, large-repository mode takes its setting from the
effective base. It increases the eligible source-read and shared analysis
budgets. A required comparison that still lacks completion evidence exits
2 in ordinary CI. Custom collection, runner controls and ambiguous link
targets can still prevent a verdict. A data link with a filename the entry
scanner cannot read as a complete name can also be refused. In the fixed
103-range feature qualification, 67 enabled runs ended without a verdict.
The two newly completed ranges both benefited from the shared step budget.
[Large-repository mode](../SPEC.md) · [Release guide](releases/v0.14.0-public-launch.md)

On macOS, a process-group probe or termination signal can return
`EPERM` during cleanup. CheckWash 0.14.0 continues checking for
the group's exit. If it cannot confirm exit and remove its scratch
directory within 15 seconds, the run reports a cleanup failure with the
scratch location and withholds the staged result. The first candidate
reported failure at its first `EPERM` on all three hosted macOS Python
versions.
[First hosted failure](RELEASING.md#macos-cleanup-correction) · [Corrected hosted source](https://github.com/taipei49314/checkwash/actions/runs/46291298584/attempts/1)

The Python expected-value pass reports a subset of comparisons that stop
at known limits. Dynamic imports, ambiguous module names, unsupported
syntax, decorators and interpreter recursion can leave other comparisons
unreported. A limit diagnostic identifies omitted work. It does not
certify the behavior of the code that was omitted.
[Threat model, rows 192 and 193](../THREATMODEL.md) · [Known limits by version](KNOWN-ISSUES-next.md)

An honest Python change can still be blocked by the broad-exception rule.
The public v0.13.2 engine and corrected candidate each passed the three
previously identified uvloop changes. The remaining history includes
6,554 comparisons for which the frequency of honest blocks is unmeasured.
[Three historical checks and residual risk](d176-cost-disposition-0.14.0.md#corrected-candidate)
