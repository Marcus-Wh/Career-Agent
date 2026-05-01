const fs = require('fs')
const path = require('path')
const os = require('os')
const { getProfile, saveProfile } = require('../lib/profileYaml')

function tmpFile(name) {
  return path.join(os.tmpdir(), name)
}

test('reads a valid yaml file', () => {
  const file = tmpFile('test-profile-read.yaml')
  fs.writeFileSync(file, 'name: Test User\nsalary_min: 80000\n')
  const result = getProfile(file)
  expect(result.name).toBe('Test User')
  expect(result.salary_min).toBe(80000)
  fs.unlinkSync(file)
})

test('saves data and reads it back', () => {
  const file = tmpFile('test-profile-rw.yaml')
  const data = {
    name: 'Test User',
    salary_min: 80000,
    certifications: ['AZ-900', 'CompTIA A+'],
    skills: ['Docker', 'Python scripting'],
    target_roles: ['Cloud Support Engineer'],
  }
  saveProfile(file, data)
  const result = getProfile(file)
  expect(result.name).toBe('Test User')
  expect(result.certifications).toContain('AZ-900')
  expect(result.skills).toContain('Docker')
  fs.unlinkSync(file)
})

test('throws on missing file', () => {
  expect(() => getProfile('/nonexistent/profile.yaml')).toThrow()
})
