const fs = require('fs')
const yaml = require('js-yaml')

function getProfile(filePath) {
  const content = fs.readFileSync(filePath, 'utf8')
  return yaml.load(content)
}

function saveProfile(filePath, data) {
  const content = yaml.dump(data, { lineWidth: -1 })
  fs.writeFileSync(filePath, content, 'utf8')
  return true
}

module.exports = { getProfile, saveProfile }
