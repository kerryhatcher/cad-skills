# Agent instructions for FerrisCAD

The repository instructions also apply to this workspace.

## Shared features

- Put feature logic in a shared crate.
- Keep client and service wrappers thin.
- Add the wrapper code necessary to make each feature available in each client and service.
- When you add a client or service, give it access to all shared features.
- Make sure that each feature has the same behavior in all clients and services.
- Put client-specific and service-specific interface code in the applicable client or service crate.
- Test the shared logic and the wrappers that you add or change.
