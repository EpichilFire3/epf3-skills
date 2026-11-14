# Needs surface rounds

Read when the test-author returns `needs surface`, or when a gate failure resumes it as one.

Extend the bundle with the named symbol, route, fixture or shape per `surface-bundle.md`
(Extending it on `needs surface`), re-run the bundle check, and resume the same agent with the
names. Never re-dispatch it within one run.

Three `needs surface` rounds on one ticket is a `blocked` report: the ticket's seam is not
reachable from a black box. Say which criterion and which missing surface. Two failed gates
count as the third round.
