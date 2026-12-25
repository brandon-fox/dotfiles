## ADDED Requirements

### Requirement: Findings never print what they matched

The leak check SHALL reject home paths, secrets, non-noreply emails, internal hosts, and the terms in the private lists. A finding SHALL name the rule and the line, and SHALL NOT print the matched text.

#### Scenario: Leak check rejects private terms and internal hosts without printing them
- **WHEN** a file holds a private term and an internal host
- **THEN** the leak check fails
- **AND** the private term is not in its output
