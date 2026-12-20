// Package backup commits one file to a remote Git repository.
package backup

import (
	"context"
	"errors"
	"fmt"
	"net"
	"strconv"
	"time"

	"github.com/go-git/go-billy/v5/memfs"
	"github.com/go-git/go-billy/v5/util"
	"github.com/go-git/go-git/v5"
	"github.com/go-git/go-git/v5/plumbing/object"
	"github.com/go-git/go-git/v5/plumbing/transport"
	"github.com/go-git/go-git/v5/plumbing/transport/ssh"
	"github.com/go-git/go-git/v5/storage/memory"
)

// A Repo is where backups go, and who signs the commits.
type Repo struct {
	URL         string
	AuthorName  string
	AuthorEmail string
	Auth        transport.AuthMethod
}

// SSHAuth returns a login for url that trusts only the hosts in the
// known_hosts file.
func SSHAuth(url, privateKey, knownHosts string) (*ssh.PublicKeys, error) {
	endpoint, err := transport.NewEndpoint(url)
	if err != nil {
		return nil, fmt.Errorf("reading the repository's address: %w", err)
	}
	auth, err := ssh.NewPublicKeysFromFile("git", privateKey, "")
	if err != nil {
		return nil, fmt.Errorf("reading the SSH key: %w", err)
	}
	hosts, err := ssh.NewKnownHostsDb(knownHosts)
	if err != nil {
		return nil, fmt.Errorf("reading known hosts: %w", err)
	}
	port := endpoint.Port
	if port <= 0 {
		port = ssh.DefaultPort
	}
	auth.HostKeyCallback = hosts.HostKeyCallback()
	// A server can have several host keys. Ask for one that's in the file, or
	// the server may offer another and be rejected.
	auth.HostKeyAlgorithms = hosts.HostKeyAlgorithms(net.JoinHostPort(endpoint.Host, strconv.Itoa(port)))
	return auth, nil
}

// Save commits and pushes one file. It reports false if the file was already
// up to date. The clone lives in memory, so nothing is left behind.
func (r *Repo) Save(ctx context.Context, filename string, content []byte, message string) (bool, error) {
	files := memfs.New()
	repo, err := git.CloneContext(ctx, memory.NewStorage(), files, &git.CloneOptions{URL: r.URL, Auth: r.Auth})
	if err != nil {
		return false, fmt.Errorf("cloning: %w", err)
	}
	if err := util.WriteFile(files, filename, content, 0o644); err != nil {
		return false, fmt.Errorf("writing %s: %w", filename, err)
	}
	worktree, err := repo.Worktree()
	if err != nil {
		return false, err
	}
	if _, err := worktree.Add(filename); err != nil {
		return false, fmt.Errorf("adding %s: %w", filename, err)
	}
	_, err = worktree.Commit(message, &git.CommitOptions{
		Author: &object.Signature{Name: r.AuthorName, Email: r.AuthorEmail, When: time.Now()},
	})
	if errors.Is(err, git.ErrEmptyCommit) {
		return false, nil
	}
	if err != nil {
		return false, fmt.Errorf("committing: %w", err)
	}
	if err := repo.PushContext(ctx, &git.PushOptions{Auth: r.Auth}); err != nil {
		return false, fmt.Errorf("pushing: %w", err)
	}
	return true, nil
}
