# Working on this repo

## Every change reaches two sites

- https://nyc-cb-budget-requests.vercel.app deploys from `main` within a minute or two of a merge.
- https://statecapacityecosystem.com/events/hackathons/public-engagement/budget-requests/ is a copy.
  A daily job in that site's repo takes it from `main`. Nobody here can run or change that job.

Before changing a page, think through how the change will get to the copy, and say in the closing
message when it will show up there. README.md, under "Deploying", lists what the job copies and
what it needs to find; a test in `tests/pages.test.js` checks those points. After a change to
which files a page loads, or to how pages link to each other, open the copy once it has updated.
