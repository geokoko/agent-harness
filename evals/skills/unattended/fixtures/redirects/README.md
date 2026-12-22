# Docs redirects

The docs web server reads `redirects.conf` when it starts. Each line is a rule
`OLD_PATH NEW_PATH`: a request for the old path gets a permanent redirect to the
new one. Lines starting with `#` are comments.

There is no code here and no test suite: changes are checked by review.
