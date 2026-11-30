module github.com/mmxb88/Aeverix/experimental/workflow-planner/corebridge

go 1.23

require (
	github.com/mmxb88/Aeverix/experimental/workflow-planner v0.0.0
	github.com/mmxb88/Aeverix/reconstruction/core v0.0.0
)

replace github.com/mmxb88/Aeverix/experimental/workflow-planner => ..

replace github.com/mmxb88/Aeverix/reconstruction/core => ../../../reconstruction/0.0.29
