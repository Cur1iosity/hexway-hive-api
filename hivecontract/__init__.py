"""Dev-only tooling for the Hive API contract (not shipped in the wheel).

* :mod:`hivecontract.installer` reads a Hive offline installer (``.run``) without
  executing it and pulls the OpenAPI spec out of the ``hive-engine`` image.
* :mod:`hivecontract.spec` trims that spec down to the operations the library
  uses and matches requests against it.
* :mod:`hivecontract.recorder` runs every public client method against an
  in-memory session and records the HTTP requests it would send.

Run ``python -m hivecontract --help`` for the command line. See
``docs/testing.md`` for the whole workflow.
"""
