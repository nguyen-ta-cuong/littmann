package cmd

// A made-up App Store behind the real commands of ipatool, for store.py, which puts this file among them. So their questions, their words and
// their exit codes can be compared with those of tests/store/ipatool, without an account, a keychain or a network. What it remembers has
// the same names in the same folder as there.

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	gohttp "net/http"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/majd/ipatool/v2/pkg/appstore"
	"github.com/majd/ipatool/v2/pkg/http"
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
		// Whoever is signed in and only has to prove it once more needs no code on a Mac that Apple knows.
		if known, err := s.AccountInfo(); err == nil {
			return appstore.LoginOutput{Account: known.Account}, nil
		}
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
	return appstore.AccountInfoOutput{Account: appstore.Account{Email: string(email), Name: "Robin Example", Password: "right", PasswordToken: "a token", DirectoryServicesID: madeUpPerson, StoreFront: "143441-1,29"}}, nil
}

// The number by which Apple knows whoever is signed in.
const madeUpPerson = "7001"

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

// The real code does this, and asks Apple below.
func (s *madeUpStore) Purchase(input appstore.PurchaseInput) error {
	return appstore.PurchaseFrom(s, input)
}

// The latest version of the terms that Apple has here.
const madeUpTerms = 290462

// Send answers for Apple when somebody gets an app: whether the account has it then, where the terms are, which ones there are, and whether a yes to them counts. The
// file `terms` says that there are new ones, and a word in it what goes wrong, as in tests/store/ipatool.
func (s *madeUpStore) Send(request http.Request, body []byte) (*gohttp.Response, error) {
	at, err := url.Parse(request.URL)
	if err != nil {
		return nil, err
	}
	word, _ := os.ReadFile(s.file("terms"))
	wrong := string(word)
	switch at.Hostname() + at.Path {
	case appstore.PrivateAppStoreAPIDomain + appstore.PrivateAppStoreAPIPathPurchase:
		id, _ := request.Payload.(*http.XMLPayload).Content["salableAdamId"].(int64)
		// With its number alone, ipatool does not know the price, and Apple refuses it.
		if id == 6400000002 {
			return answer(200, `<plist version="1.0"><dict><key>failureType</key><string>2019</string></dict></plist>`), nil
		}
		// Apple says that the account has it already. ipatool believes that, and whether it is so shows when the app is fetched.
		if s.has("withheld") {
			return answer(200, `<plist version="1.0"><dict><key>failureType</key><string>5002</string></dict></plist>`), nil
		}
		if s.has("terms") {
			return answer(200, `<plist version="1.0"><dict><key>jingleDocType</key><string>buyProductFailure</string><key>action</key><dict><key>kind</key><string>Goto</string><key>url</key><string>https://buy.itunes.apple.com/WebObjects/MZFinance.woa/wa/com.apple.jingle.app.finance.DirectAction/termsPage</string></dict></dict></plist>`), nil
		}
		if err := os.WriteFile(s.file(s.owned(id)), nil, 0o600); err != nil {
			return nil, err
		}
		return answer(200, `<plist version="1.0"><dict><key>jingleDocType</key><string>purchaseSuccess</string><key>status</key><integer>0</integer></dict></plist>`), nil
	case appstore.PrivateInitDomain + appstore.PrivateInitPath:
		return answer(200, `<plist version="1.0"><dict><key>storeFrontId</key><string>143441</string><key>currentStorefrontCountryCodeISO2A</key><string>US</string><key>urlBag</key><dict><key>getTermsByCountryAndTypeSrv</key><string>https://amp-account.itunes.apple.com/account/terms/info</string><key>terms-check</key><string>https://buy.itunes.apple.com/account/terms</string></dict></dict></plist>`), nil
	case "amp-account.itunes.apple.com/account/terms/info":
		if wrong == "offline" {
			// What Go says then, and what ipatool puts in front of that.
			gone := &net.OpError{Op: "dial", Net: "tcp", Err: &net.DNSError{Err: "no such host", Name: at.Hostname(), IsNotFound: true}}
			return nil, fmt.Errorf("store request: %w", fmt.Errorf("store HTTP transport: %w", &url.Error{Op: "Get", URL: request.URL, Err: gone}))
		}
		if wrong == "expired" {
			return answer(401, ""), nil
		}
		return answer(200, fmt.Sprintf(`{"status":0,"termsVersionId":%d,"latestTermsVersionId":%d}`, madeUpTerms-1, madeUpTerms)), nil
	case "buy.itunes.apple.com/account/terms":
		var yes struct {
			ID       string `json:"id"`
			Accepted int    `json:"accepted"`
		}
		// A yes counts for whoever gives it, and for what there is now.
		if json.Unmarshal(body, &yes) != nil || request.Method != http.MethodPOST || yes.ID != madeUpPerson || yes.Accepted != madeUpTerms || wrong == "unconfirmed" {
			return answer(200, `{"status":0,"isCurrent":false}`), nil
		}
		if wrong == "" {
			if err := os.Remove(s.file("terms")); err != nil {
				return nil, err
			}
		}
		note, err := os.OpenFile(s.file("accepted"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600)
		if err != nil {
			return nil, err
		}
		defer note.Close()
		_, err = fmt.Fprintln(note, yes.Accepted)
		return answer(200, `{"status":0,"isCurrent":true}`), err
	}
	return nil, errors.New("nobody here answers for " + request.URL)
}

func (s *madeUpStore) Do(*gohttp.Request) (*gohttp.Response, error) {
	return nil, errors.New("nobody here answers for that")
}

func answer(status int, text string) *gohttp.Response {
	return &gohttp.Response{StatusCode: status, Header: gohttp.Header{}, Body: io.NopCloser(strings.NewReader(text))}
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
