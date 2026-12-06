Feature: Corporate locked-down overlay and TLS isolation

  @live
  Scenario: Work profile attaches private overlay and corporate CA bundle
    Given an isolated temporary home directory
    And a private overlay directory with a corporate CA bundle
    When I install dotfiles with profile "work" and the private overlay
    And I start an interactive bash shell behind an HTTP proxy
    Then SSL_CERT_FILE points to the overlay CA bundle
    And NO_PROXY includes localhost and 127.0.0.1
    And running "dotfiles-doctor --json" reports overlay_active true and ca_status "ok"
