import { useState } from 'react'
import Button from '../common/Button'
import Input from '../common/Input'

const initialFormState = {
  fullName: '',
  dateOfBirth: '',
  gender: '',
  phone: '',
  email: '',
  address: '',
  allergies: '',
}

function PatientForm({ onSubmit, onCancel }) {
  const [formData, setFormData] = useState(initialFormState)
  const [errors, setErrors] = useState({})

  const handleChange = (event) => {
    const { name, value } = event.target
    setFormData((prev) => ({ ...prev, [name]: value }))
    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: '' }))
    }
  }

  const validate = () => {
    const nextErrors = {}
    if (!formData.fullName.trim()) {
      nextErrors.fullName = 'Full name is required.'
    }
    if (!formData.dateOfBirth) {
      nextErrors.dateOfBirth = 'Date of birth is required.'
    }
    if (!formData.gender) {
      nextErrors.gender = 'Please select a gender.'
    }
    if (!formData.phone.trim()) {
      nextErrors.phone = 'Phone number is required.'
    }
    if (formData.email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email.trim())) {
      nextErrors.email = 'Please enter a valid email address.'
    }
    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  const handleSubmit = (event) => {
    event.preventDefault()
    if (!validate()) return

    onSubmit({
      fullName: formData.fullName.trim(),
      dateOfBirth: formData.dateOfBirth,
      gender: formData.gender,
      phone: formData.phone.trim(),
      email: formData.email.trim(),
      address: formData.address.trim(),
      allergies: formData.allergies.trim() || 'None reported',
    })
    setFormData(initialFormState)
    setErrors({})
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
        Demonstration only: new patients are stored in temporary browser state and are not saved to PostgreSQL yet.
      </div>

      <Input
        label="Full Name"
        name="fullName"
        value={formData.fullName}
        onChange={handleChange}
        placeholder="e.g., Alex Morgan (Demo)"
        error={errors.fullName}
        required
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          label="Date of Birth"
          name="dateOfBirth"
          type="date"
          value={formData.dateOfBirth}
          onChange={handleChange}
          error={errors.dateOfBirth}
          required
        />

        <div>
          <label
            htmlFor="gender"
            className="mb-1.5 block text-sm font-medium text-slate-700"
          >
            Gender<span className="ml-0.5 text-rose-500">*</span>
          </label>
          <select
            id="gender"
            name="gender"
            value={formData.gender}
            onChange={handleChange}
            className={`w-full rounded-lg border bg-white px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 ${
              errors.gender
                ? 'border-rose-300 focus:border-rose-500 focus:ring-rose-100'
                : 'border-slate-200 focus:border-teal-500 focus:ring-teal-100'
            }`}
          >
            <option value="">Select gender</option>
            <option value="Female">Female</option>
            <option value="Male">Male</option>
            <option value="Other">Other</option>
            <option value="Prefer not to say">Prefer not to say</option>
          </select>
          {errors.gender && <p className="mt-1 text-xs text-rose-600">{errors.gender}</p>}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          label="Phone"
          name="phone"
          value={formData.phone}
          onChange={handleChange}
          placeholder="+1 (555) 010-0000"
          error={errors.phone}
          required
        />
        <Input
          label="Email"
          name="email"
          type="email"
          value={formData.email}
          onChange={handleChange}
          placeholder="name@demo.local"
          error={errors.email}
        />
      </div>

      <Input
        label="Address"
        name="address"
        value={formData.address}
        onChange={handleChange}
        placeholder="Street address, city"
      />

      <div>
        <label
          htmlFor="allergies"
          className="mb-1.5 block text-sm font-medium text-slate-700"
        >
          Allergies
        </label>
        <textarea
          id="allergies"
          name="allergies"
          rows={2}
          value={formData.allergies}
          onChange={handleChange}
          placeholder="List known allergies or leave blank for none reported"
          className="w-full rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100"
        />
      </div>

      <div className="flex justify-end gap-2.5 border-t border-slate-200 pt-4">
        <Button variant="outline" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" variant="primary">
          Save Patient (Demo)
        </Button>
      </div>
    </form>
  )
}

export default PatientForm
