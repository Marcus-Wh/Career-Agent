// renderer/profile.js
let profileData = null

// ── Tag input helper ──────────────────────────────────────────────────────────

function renderTags(containerId, inputId, items) {
  const container = document.getElementById(containerId)
  container.innerHTML = ''

  items.forEach((item, i) => {
    const tag = document.createElement('span')
    tag.className = 'tag'
    const text = document.createTextNode(item + ' ')
    const removeBtn = document.createElement('button')
    removeBtn.textContent = '×'
    removeBtn.addEventListener('click', () => {
      items.splice(i, 1)
      renderTags(containerId, inputId, items)
    })
    tag.appendChild(text)
    tag.appendChild(removeBtn)
    container.appendChild(tag)
  })

  const input = document.getElementById(inputId)
  input.onkeydown = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      const val = input.value.trim()
      if (val) {
        items.push(val)
        input.value = ''
        renderTags(containerId, inputId, items)
      }
    }
  }
}

// ── Load and render profile ───────────────────────────────────────────────────

async function loadProfile() {
  profileData = await window.api.getProfile()
  if (!profileData) {
    const form = document.querySelector('.profile-form')
    form.innerHTML = ''
    const p = document.createElement('p')
    p.textContent = 'Could not load profile.yaml'
    p.style.color = 'var(--red)'  // inline style set via JS is allowed — CSP only blocks style attributes in HTML markup
    form.appendChild(p)
    return
  }

  document.getElementById('profile-name').value = profileData.name || ''
  document.getElementById('profile-location').value = profileData.location || ''
  document.getElementById('profile-remote').value =
    profileData.remote_preference || 'remote_first'
  document.getElementById('profile-salary').value = profileData.salary_min || ''

  renderTags('tags-certs', 'input-certs', profileData.certifications || [])
  renderTags('tags-skills', 'input-skills', profileData.skills || [])
  renderTags('tags-roles', 'input-roles', profileData.target_roles || [])
}

// ── Wiring ────────────────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  // Load profile when profile tab is clicked
  document.querySelector('[data-tab="profile"]').addEventListener('click', loadProfile)

  document.getElementById('btn-save-profile').addEventListener('click', async () => {
    if (!profileData) return

    const updated = {
      ...profileData,
      name: document.getElementById('profile-name').value.trim(),
      location: document.getElementById('profile-location').value.trim(),
      remote_preference: document.getElementById('profile-remote').value,
      salary_min: parseInt(document.getElementById('profile-salary').value, 10) || 0,
      certifications: profileData.certifications,
      skills: profileData.skills,
      target_roles: profileData.target_roles,
    }

    const msg = document.getElementById('profile-save-msg')
    try {
      await window.api.saveProfile(updated)
      profileData = updated
      msg.textContent = '✓ Saved — re-run Score Jobs for updated matches'
      msg.className = 'success'
      setTimeout(() => { msg.textContent = '' }, 4000)
    } catch (e) {
      msg.textContent = 'Save failed: ' + e.message
      msg.className = 'error'
    }
  })
})
