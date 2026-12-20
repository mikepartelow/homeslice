package backup

import (
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/go-git/go-git/v5"
	"github.com/go-git/go-git/v5/config"
	"github.com/go-git/go-git/v5/plumbing/object"
)

// remote returns the path of a bare repository with one commit.
func remote(t *testing.T) string {
	t.Helper()
	bare, seed := t.TempDir(), t.TempDir()
	if _, err := git.PlainInit(bare, true); err != nil {
		t.Fatal(err)
	}
	repo, err := git.PlainInit(seed, false)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(seed, "README.md"), []byte("backups"), 0o600); err != nil {
		t.Fatal(err)
	}
	worktree, err := repo.Worktree()
	if err != nil {
		t.Fatal(err)
	}
	if _, err := worktree.Add("README.md"); err != nil {
		t.Fatal(err)
	}
	author := &object.Signature{Name: "seed", Email: "seed@example.com", When: time.Now()}
	if _, err := worktree.Commit("start", &git.CommitOptions{Author: author}); err != nil {
		t.Fatal(err)
	}
	if _, err := repo.CreateRemote(&config.RemoteConfig{Name: "origin", URLs: []string{bare}}); err != nil {
		t.Fatal(err)
	}
	if err := repo.Push(&git.PushOptions{}); err != nil {
		t.Fatal(err)
	}
	return bare
}

func TestSave(t *testing.T) {
	url := remote(t)
	repo := &Repo{URL: url, AuthorName: "me", AuthorEmail: "me@example.com"}

	for _, step := range []struct {
		content string
		want    bool
	}{{"one", true}, {"one", false}, {"two", true}} {
		pushed, err := repo.Save(t.Context(), "backup.json", []byte(step.content), "1 task")
		if err != nil {
			t.Fatal(err)
		}
		if pushed != step.want {
			t.Errorf("saving %q: pushed = %v, want %v", step.content, pushed, step.want)
		}
	}

	bare, err := git.PlainOpen(url)
	if err != nil {
		t.Fatal(err)
	}
	head, err := bare.Head()
	if err != nil {
		t.Fatal(err)
	}
	commit, err := bare.CommitObject(head.Hash())
	if err != nil {
		t.Fatal(err)
	}
	file, err := commit.File("backup.json")
	if err != nil {
		t.Fatal(err)
	}
	if content, _ := file.Contents(); content != "two" {
		t.Errorf("remote has %q", content)
	}
	if commit.Author.Name != "me" || commit.Message != "1 task" {
		t.Errorf("commit by %q: %q", commit.Author.Name, commit.Message)
	}
}

func TestSaveReportsAMissingRepository(t *testing.T) {
	repo := &Repo{URL: filepath.Join(t.TempDir(), "nope")}
	if _, err := repo.Save(t.Context(), "backup.json", nil, ""); err == nil {
		t.Error("want an error")
	}
}
