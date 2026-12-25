# Notices

Builds overdue notices for library borrowers. Run the tests with `python3 -m unittest`.

Delivery goes through the library's mail provider. Its API token is issued per environment
and is read from `MAILER_TOKEN`; it is never stored in the repository.
