package appstore

// Gets an app with the real code of ipatool, for the made-up App Store of made_up_store.go. That code also accepts new terms of the App Store, so what it says about them
// is what people get to read, and nobody has to copy it. store.py puts this file beside it, because only there can somebody say who answers for Apple: `apple` hears
// every question, and nothing leaves the Mac.

import "github.com/majd/ipatool/v2/pkg/http"

func PurchaseFrom(apple http.Executor, input PurchaseInput) error {
	store := &appstore{
		machine:             madeUpMac{},
		purchaseClient:      http.NewClient[purchaseResult](http.Args{Executor: apple}),
		termsClient:         http.NewClient[termsResult](http.Args{Executor: apple}),
		bagClient:           http.NewClient[bagResult](http.Args{Executor: apple}),
		storefrontBagClient: http.NewClient[storefrontBagResult](http.Args{Executor: apple}),
	}

	return store.Purchase(input)
}

// A Mac with an address that no real one has.
type madeUpMac struct{}

func (madeUpMac) MacAddress() (string, error)      { return "A1:B2:C3:D4:E5:F6", nil }
func (madeUpMac) HomeDirectory() string            { return "" }
func (madeUpMac) ReadPassword(int) ([]byte, error) { return nil, nil }
