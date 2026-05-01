const { computeStats } = require('../lib/stats')

test('counts totals correctly', () => {
  const jobs = [
    { fit_score: 75, status: 'new' },
    { fit_score: 55, status: 'applied' },
    { fit_score: 30, status: 'new' },
  ]
  const result = computeStats(jobs)
  expect(result.total).toBe(3)
  expect(result.apply).toBe(1)
  expect(result.review).toBe(1)
  expect(result.skip).toBe(1)
  expect(result.applied).toBe(1)
})

test('treats null fit_score as 0', () => {
  const jobs = [{ fit_score: null, status: 'new' }]
  const result = computeStats(jobs)
  expect(result.skip).toBe(1)
  expect(result.apply).toBe(0)
})

test('handles empty array', () => {
  const result = computeStats([])
  expect(result.total).toBe(0)
  expect(result.apply).toBe(0)
  expect(result.applied).toBe(0)
})

test('score of exactly 70 counts as apply', () => {
  const jobs = [{ fit_score: 70, status: 'new' }]
  expect(computeStats(jobs).apply).toBe(1)
})

test('score of exactly 50 counts as review', () => {
  const jobs = [{ fit_score: 50, status: 'new' }]
  expect(computeStats(jobs).review).toBe(1)
})
