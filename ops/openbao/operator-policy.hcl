path "auth/token/create/napas-member-app" {
  capabilities = ["update"]
  allowed_parameters = {
    "policies" = ["napas-member-app"]
    "ttl" = ["8h"]
    "explicit_max_ttl" = ["8h"]
    "renewable" = [false]
    "no_default_policy" = [true]
  }
  required_parameters = ["policies", "ttl", "explicit_max_ttl", "renewable", "no_default_policy"]
}
path "auth/token/lookup-self" {
  capabilities = ["read"]
}
path "auth/token/revoke-accessor" {
  capabilities = ["update"]
}
path "transit/keys/napas-member-escrow/rotate" {
  capabilities = ["update"]
}
path "transit/keys/napas-member-escrow" {
  capabilities = ["read"]
}
path "sys/storage/raft/snapshot" {
  capabilities = ["read", "update"]
}
