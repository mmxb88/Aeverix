module github.com/mmxb8/Aevrix/integrations/stripe

go 1.24.0

require (
	github.com/mmxb8/Aevrix v0.0.0
	github.com/stripe/stripe-go/v87 v87.0.0
)

require github.com/shopspring/decimal v1.4.0 // indirect

replace github.com/mmxb8/Aevrix => ../..
