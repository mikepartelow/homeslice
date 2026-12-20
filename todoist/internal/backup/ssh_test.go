package backup

import (
	"crypto/ecdsa"
	"crypto/ed25519"
	"crypto/elliptic"
	"crypto/rand"
	"encoding/pem"
	"net"
	"os"
	"path/filepath"
	"testing"

	"golang.org/x/crypto/ssh"
	"golang.org/x/crypto/ssh/knownhosts"
)

func newKey(t *testing.T, key any, err error) ssh.Signer {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
	signer, err := ssh.NewSignerFromKey(key)
	if err != nil {
		t.Fatal(err)
	}
	return signer
}

// server starts an SSH server with the given host keys and returns its address.
func server(t *testing.T, hostKeys ...ssh.Signer) string {
	t.Helper()
	config := &ssh.ServerConfig{
		PublicKeyCallback: func(ssh.ConnMetadata, ssh.PublicKey) (*ssh.Permissions, error) { return nil, nil },
	}
	for _, key := range hostKeys {
		config.AddHostKey(key)
	}
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = listener.Close() })
	go func() {
		for {
			conn, err := listener.Accept()
			if err != nil {
				return
			}
			go func() {
				defer func() { _ = conn.Close() }()
				if _, _, requests, err := ssh.NewServerConn(conn, config); err == nil {
					ssh.DiscardRequests(requests)
				}
			}()
		}
	}()
	return listener.Addr().String()
}

func TestSSHAuthTrustsOnlyKnownHostKeys(t *testing.T) {
	_, edKey, err := ed25519.GenerateKey(rand.Reader)
	ed := newKey(t, edKey, err)
	_, otherKey, err := ed25519.GenerateKey(rand.Reader)
	other := newKey(t, otherKey, err)
	ecKey, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	ec := newKey(t, ecKey, err)

	dir := t.TempDir()
	block, err := ssh.MarshalPrivateKey(otherKey, "")
	if err != nil {
		t.Fatal(err)
	}
	privateKey := filepath.Join(dir, "key")
	if err := os.WriteFile(privateKey, pem.EncodeToMemory(block), 0o600); err != nil {
		t.Fatal(err)
	}

	// Like GitHub, the server has several host keys.
	address := server(t, ec, ed)
	for name, test := range map[string]struct {
		known   ssh.Signer
		trusted bool
	}{
		"the first host key":  {ec, true},
		"another host key":    {ed, true},
		"an unknown host key": {other, false},
	} {
		t.Run(name, func(t *testing.T) {
			knownHosts := filepath.Join(t.TempDir(), "known_hosts")
			line := knownhosts.Line([]string{address}, test.known.PublicKey())
			if err := os.WriteFile(knownHosts, []byte(line+"\n"), 0o600); err != nil {
				t.Fatal(err)
			}
			auth, err := SSHAuth("ssh://git@"+address+"/backup.git", privateKey, knownHosts)
			if err != nil {
				t.Fatal(err)
			}
			config, err := auth.ClientConfig()
			if err != nil {
				t.Fatal(err)
			}
			client, err := ssh.Dial("tcp", address, config)
			if err == nil {
				_ = client.Close()
			}
			if trusted := err == nil; trusted != test.trusted {
				t.Errorf("trusted = %v, want %v (error: %v)", trusted, test.trusted, err)
			}
		})
	}
}
