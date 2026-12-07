FROM debian:bookworm-slim

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends postfix ssl-cert \
    && rm -f /etc/ssl/private/ssl-cert-snakeoil.key /etc/ssl/certs/ssl-cert-snakeoil.pem \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 2000 newsletter \
    && useradd --uid 2000 --gid newsletter --no-create-home newsletter \
    && install -d -m 0750 -o newsletter -g newsletter /var/mail/citywatch \
    && postconf -e \
        'myhostname = coolify.cargobay.dev' \
        'mydestination =' \
        'inet_interfaces = all' \
        'inet_protocols = ipv4' \
        'mynetworks = 127.0.0.0/8' \
        'relay_domains =' \
        'smtpd_relay_restrictions = reject_unauth_destination' \
        'smtpd_recipient_restrictions = reject_unlisted_recipient' \
        'virtual_alias_maps =' \
        'virtual_mailbox_domains = inbound.cargobay.dev' \
        'virtual_mailbox_maps = hash:/etc/postfix/newsletter-recipients' \
        'virtual_mailbox_base = /var/mail/citywatch' \
        'virtual_uid_maps = static:2000' \
        'virtual_gid_maps = static:2000' \
        'recipient_delimiter =' \
        'message_size_limit = 26214400' \
        'smtpd_tls_security_level = may' \
    && echo 'newsletters@inbound.cargobay.dev newsletters/' > /etc/postfix/newsletter-recipients \
    && postmap /etc/postfix/newsletter-recipients

EXPOSE 25
CMD ["sh", "-ec", "make-ssl-cert generate-default-snakeoil && exec postfix start-fg"]
