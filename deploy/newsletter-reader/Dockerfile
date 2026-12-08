FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends openssh-server rsync python3 \
    && rm -rf /var/lib/apt/lists/* /etc/ssh/ssh_host_* \
    && if [ ! -x /usr/bin/rrsync ]; then gzip -dc /usr/share/doc/rsync/scripts/rrsync.gz > /usr/bin/rrsync && chmod 0755 /usr/bin/rrsync; fi \
    && /usr/bin/rrsync -help >/dev/null \
    && groupadd -g 2000 reader && useradd -u 2000 -g reader -m reader \
    && usermod -p '*' reader && mkdir -p /run/sshd /etc/ssh/reader-keys
COPY authorized_keys /etc/ssh/reader-keys/reader
RUN chmod 0644 /etc/ssh/reader-keys/reader && printf '%s\n' \
    'Port 2222' 'HostKey /hostkey/ed25519' 'AllowUsers reader' \
    'AuthorizedKeysFile /etc/ssh/reader-keys/%u' 'AuthenticationMethods publickey' \
    'PasswordAuthentication no' 'KbdInteractiveAuthentication no' 'PermitRootLogin no' \
    'DisableForwarding yes' 'PermitTTY no' 'ForceCommand /usr/bin/rrsync -ro /mail/newsletters/new' > /etc/ssh/sshd_config
CMD ["sh","-ec","test -f /hostkey/ed25519 || ssh-keygen -q -t ed25519 -N '' -f /hostkey/ed25519; ssh-keygen -lf /hostkey/ed25519.pub; exec /usr/sbin/sshd -D -e"]
