# Pinned Intermediate CA Bundles

Some Sri Lankan hospital servers (for example `nawaloka.com`) occasionally serve an incomplete TLS certificate chain (missing an intermediate CA certificate).

Per ADR-0004 and Ticket 13, **MediBridge spiders must NEVER disable TLS verification (`verify=False`)**.
Instead, place the verified PEM intermediate CA certificate at:

- `apps/crawler/certs/nawaloka_ca.pem`

`crawler.tls.PinnedCABundleContextFactory` merges this bundle with the standard `certifi` root CAs while preserving full certificate chain, hostname, and expiry verification.
