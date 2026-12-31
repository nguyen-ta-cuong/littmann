package cmd

// A made-up App Store behind the real commands of ipatool, for store.py, which puts this file among them. So their questions, their words and
// their exit codes can be compared with those of tests/store/ipatool, without an account, a keychain or a network. What it remembers has
// the same names in the same folder as there.

import (
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/majd/ipatool/v2/pkg/appstore"
)

type madeUpStore struct{ home string }

func newMadeUpStore() *madeUpStore { return &madeUpStore{home: os.Getenv("MADE_UP_STORE")} }

func (s *madeUpStore) file(name string) string { return filepath.Join(s.home, name) }

func (s *madeUpStore) has(name string) bool {
	_, err := os.Stat(s.file(name))
	return err == nil
}

var madeUpApps = []appstore.App{
	{ID: 6400000001, BundleID: "com.example.nimbus", Name: "Nimbus: Weather & Radar", Version: "7.3.2", Platforms: []appstore.Platform{"iphone", "ipad"}},
	{ID: 6400000002, BundleID: "com.example.ferry", Name: "Ferry Timetable", Version: "2.1", Price: 4.99, Platforms: []appstore.Platform{"iphone"}},
	{ID: 6400000003, BundleID: "com.example.tides", Name: "Tides Today", Version: "3.0.1", Platforms: []appstore.Platform{"iphone"}},
}

func (s *madeUpStore) Login(input appstore.LoginInput) (appstore.LoginOutput, error) {
	// ipatool signs in once more by itself when a session has expired. The file has what Apple says to that.
	if why, err := os.ReadFile(s.file("expired")); err == nil {
		if len(why) > 0 {
			return appstore.LoginOutput{}, errors.New(string(why))
		}
		return appstore.LoginOutput{}, appstore.ErrAuthCodeRequired
	}
	if input.Password != "right" {
		return appstore.LoginOutput{}, errors.New("Your Apple Account or password was incorrect.")
	}
	if input.AuthCode == "" {
		return appstore.LoginOutput{}, appstore.ErrAuthCodeRequired
	}
	if input.AuthCode != "123456" {
		return appstore.LoginOutput{}, fmt.Errorf("apple did not complete verification; try a fresh 2FA code: %w", appstore.ErrInvalidAuthCode)
	}
	if err := os.WriteFile(s.file("account"), []byte(input.Email), 0o600); err != nil {
		return appstore.LoginOutput{}, err
	}
	return appstore.LoginOutput{Account: appstore.Account{Email: input.Email, Name: "Robin Example"}}, nil
}

func (s *madeUpStore) AccountInfo() (appstore.AccountInfoOutput, error) {
	email, err := os.ReadFile(s.file("account"))
	if err != nil {
		// What the library for keychains says, github.com/byteness/keyring, and what ipatool puts around it.
		return appstore.AccountInfoOutput{}, fmt.Errorf("failed to get account: %w", fmt.Errorf("failed to get item: %w", errors.New("The specified item could not be found in the keyring")))
	}
	return appstore.AccountInfoOutput{Account: appstore.Account{Email: string(email), Name: "Robin Example"}}, nil
}

func (s *madeUpStore) Revoke() error { return os.Remove(s.file("account")) }

func (s *madeUpStore) Lookup(input appstore.LookupInput) (appstore.LookupOutput, error) {
	for _, a := range madeUpApps {
		if (input.AppID != 0 && a.ID == input.AppID) || (input.BundleID != "" && a.BundleID == input.BundleID) {
			return appstore.LookupOutput{App: a}, nil
		}
	}
	return appstore.LookupOutput{}, appstore.ErrAppNotFound
}

func (s *madeUpStore) Search(input appstore.SearchInput) (appstore.SearchOutput, error) {
	var out []appstore.App
	for _, a := range madeUpApps {
		if strings.Contains(strings.ToLower(a.Name), strings.ToLower(input.Term)) {
			out = append(out, a)
		}
	}
	return appstore.SearchOutput{Count: len(out), Results: out}, nil
}

func (s *madeUpStore) OwnedApps(input appstore.OwnedAppsInput) (appstore.OwnedAppsOutput, error) {
	a := madeUpApps[0]
	a.PurchaseDate = time.Date(2026, 3, 1, 9, 30, 0, 0, time.UTC)
	return appstore.OwnedAppsOutput{Count: 1, TotalCount: 1, Page: input.Page, Results: []appstore.App{a}}, nil
}

func (s *madeUpStore) owned(id int64) string { return "owned-" + strconv.FormatInt(id, 10) }

func (s *madeUpStore) Purchase(input appstore.PurchaseInput) error {
	if input.App.Price > 0 {
		return errors.New("purchasing paid apps is not supported")
	}
	// With its number alone, ipatool does not know the price, and Apple refuses it.
	if input.App.ID == 6400000002 {
		return fmt.Errorf("failed to purchase item with param '%s': %w", appstore.PricingParameterAppStore, errors.New("something went wrong"))
	}
	return os.WriteFile(s.file(s.owned(input.App.ID)), nil, 0o600)
}

func (s *madeUpStore) licensed(id int64) error {
	if s.has("expired") {
		return appstore.ErrPasswordTokenExpired
	}
	if !s.has(s.owned(id)) {
		return appstore.ErrLicenseRequired
	}
	return nil
}

func (s *madeUpStore) Download(input appstore.DownloadInput) (appstore.DownloadOutput, error) {
	if err := s.licensed(input.App.ID); err != nil {
		return appstore.DownloadOutput{}, err
	}
	from, err := os.Open(s.file("app.ipa"))
	if err != nil {
		return appstore.DownloadOutput{}, errors.New("received error: This item is no longer available")
	}
	defer from.Close()
	to, err := os.Create(input.OutputPath + ".tmp")
	if err != nil {
		return appstore.DownloadOutput{}, err
	}
	defer to.Close()
	size, err := from.Seek(0, io.SeekEnd)
	if err != nil {
		return appstore.DownloadOutput{}, err
	}
	if _, err := from.Seek(0, io.SeekStart); err != nil {
		return appstore.DownloadOutput{}, err
	}
	// The bar hears the same as from downloadFileAttempt of ipatool.
	var writer io.Writer = to
	if input.Progress != nil {
		input.Progress.ChangeMax64(size)
		if err := input.Progress.Set64(0); err != nil {
			return appstore.DownloadOutput{}, err
		}
		writer = io.MultiWriter(to, input.Progress)
	}
	// In four pieces, with a pause between them that is longer than the one of the bar between two drawings.
	for i := int64(0); i < 4; i++ {
		time.Sleep(100 * time.Millisecond)
		if i == 2 && s.has("cut") {
			return appstore.DownloadOutput{}, errors.New("failed to download file: download is incomplete: unexpected EOF")
		}
		if _, err := io.CopyN(writer, from, size*(i+1)/4-size*i/4); err != nil {
			return appstore.DownloadOutput{}, err
		}
	}
	return appstore.DownloadOutput{DestinationPath: input.OutputPath, SinfsApplied: true}, os.Rename(input.OutputPath+".tmp", input.OutputPath)
}

func (s *madeUpStore) ReplicateSinf(appstore.ReplicateSinfInput) error { return nil }

func (s *madeUpStore) ListVersions(input appstore.ListVersionsInput) (appstore.ListVersionsOutput, error) {
	if err := s.licensed(input.App.ID); err != nil {
		return appstore.ListVersionsOutput{}, err
	}
	ids := []string{}
	for i := 0; i < 23; i++ {
		ids = append(ids, strconv.Itoa(870000000+i*1000))
	}
	return appstore.ListVersionsOutput{ExternalVersionIdentifiers: ids, LatestExternalVersionID: ids[len(ids)-1]}, nil
}

func (s *madeUpStore) GetVersionMetadata(input appstore.GetVersionMetadataInput) (appstore.GetVersionMetadataOutput, error) {
	if err := s.licensed(input.App.ID); err != nil {
		return appstore.GetVersionMetadataOutput{}, err
	}
	n, _ := strconv.Atoi(input.VersionID)
	i := (n - 870000000) / 1000
	return appstore.GetVersionMetadataOutput{DisplayVersion: fmt.Sprintf("%d.%d.%d", 5+i/8, i%8, i%3), ReleaseDate: time.Date(2025+i/12, time.Month(i%12+1), i+1, 8, 0, 0, 0, time.UTC)}, nil
}

func (s *madeUpStore) Bag(appstore.BagInput) (appstore.BagOutput, error) { return appstore.BagOutput{}, nil }
