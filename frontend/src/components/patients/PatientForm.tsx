import React, { useEffect, useState } from "react";
import { useI18n } from "@/i18n/I18nProvider";
import { useDoctors } from "@/hooks/useApi";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Textarea } from "@/components/ui/Textarea";
import { Button } from "@/components/ui/Button";
import { isValidEmail } from "@/utils/format";

export type PatientFormValues = {
  name: string;
  age: string;
  gender: string;
  phone: string;
  email: string;
  address: string;
  doctorId: string;
};

export const emptyPatientForm: PatientFormValues = {
  name: "",
  age: "",
  gender: "",
  phone: "",
  email: "",
  address: "",
  doctorId: "",
};

export const PatientForm: React.FC<{
  initial?: Partial<PatientFormValues>;
  submitting?: boolean;
  submitLabel: string;
  onSubmit: (values: PatientFormValues) => void;
  onCancel: () => void;
}> = ({ initial, submitting, submitLabel, onSubmit, onCancel }) => {
  const { t } = useI18n();
  const { data: doctorsData } = useDoctors();
  const doctors = doctorsData?.items ?? [];

  const [values, setValues] = useState<PatientFormValues>({ ...emptyPatientForm, ...initial });
  const [errors, setErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    setValues({ ...emptyPatientForm, ...initial });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initial?.name, initial?.phone, initial?.email, initial?.age, initial?.gender, initial?.address, initial?.doctorId]);

  const set = (key: keyof PatientFormValues, value: string) => {
    setValues((v) => ({ ...v, [key]: value }));
    setErrors((e) => ({ ...e, [key]: "" }));
  };

  const validate = () => {
    const e: Record<string, string> = {};
    if (!values.name.trim()) e.name = t.errors.required;
    if (values.age) {
      const n = Number(values.age);
      if (!Number.isFinite(n) || n < 0 || n > 150) e.age = t.errors.invalidAge;
    }
    if (values.email && !isValidEmail(values.email)) e.email = t.errors.invalidEmail;
    if (values.phone && values.phone.replace(/[^\d]/g, "").length < 6) e.phone = t.errors.invalidPhone;
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const submit = (ev: React.FormEvent) => {
    ev.preventDefault();
    if (!validate()) return;
    onSubmit(values);
  };

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label={`${t.patients.name} *`}
          value={values.name}
          onChange={(e) => set("name", e.target.value)}
          error={errors.name}
          placeholder="Asha Patil"
          autoFocus
        />
        <Input
          label={t.patients.age}
          type="number"
          min={0}
          max={150}
          value={values.age}
          onChange={(e) => set("age", e.target.value)}
          error={errors.age}
          placeholder="54"
        />
        <Select label={t.patients.gender} value={values.gender} onChange={(e) => set("gender", e.target.value)}>
          <option value="">{t.common.none}</option>
          <option value="Male">{t.patients.male}</option>
          <option value="Female">{t.patients.female}</option>
          <option value="Other">{t.patients.other}</option>
        </Select>
        <Input
          label={t.patients.phone}
          value={values.phone}
          onChange={(e) => set("phone", e.target.value)}
          error={errors.phone}
          placeholder="+91 98765 43210"
          inputMode="tel"
        />
        <Input
          label={t.patients.email}
          type="email"
          value={values.email}
          onChange={(e) => set("email", e.target.value)}
          error={errors.email}
          placeholder="patient@example.com"
        />
        <Select label={t.patients.doctor} value={values.doctorId} onChange={(e) => set("doctorId", e.target.value)}>
          <option value="">{t.patients.noDoctor}</option>
          {doctors.map((d: any) => (
            <option key={d.id} value={d.id}>
              {d.name} ({d.role === "doctor" ? t.roles.doctor : t.roles.admin})
            </option>
          ))}
        </Select>
      </div>
      <Textarea
        label={`${t.patients.address} (${t.common.optional})`}
        value={values.address}
        onChange={(e) => set("address", e.target.value)}
        rows={2}
        placeholder="Village / town, district"
      />
      <div className="flex justify-end gap-3 pt-1">
        <Button variant="ghost" onClick={onCancel} type="button">
          {t.common.cancel}
        </Button>
        <Button type="submit" loading={submitting}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
};

export default PatientForm;
