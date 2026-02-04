from flask import Flask, render_template, request, redirect, url_for, make_response
import mysql.connector
from fpdf import FPDF
import os
from io import BytesIO
from flask import send_file

app = Flask(__name__)

db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'db_sazkiya_rapor'
}

class PDF(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 12)
        self.cell(0, 10, 'RAPOR PESERTA DIDIK', align='C')
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', '', 8)
        self.cell(0, 10, f'Halaman {self.page_no()}', align='C')


def get_db_connection():
    return mysql.connector.connect(**db_config)

def generate_id_nilai():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT id_nilai
        FROM tb_nilai_sazkiya
        WHERE id_nilai LIKE 'NLI%'
        ORDER BY CAST(SUBSTRING(id_nilai, 4) AS UNSIGNED) DESC
        LIMIT 1
    """)
    row = cursor.fetchone()

    if row:
        nomor = int(row['id_nilai'][3:]) + 1
    else:
        nomor = 1

    cursor.close()
    conn.close()

    return f"NLI{nomor:03d}"

@app.route('/', methods=['GET', 'POST'])
def index():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    nis_filter = request.args.get('nis', '')
    kelas_filter = request.args.get('kelas', '')
    tahun_ajaran_filter = request.args.get('tahun_ajaran', '')
    semester_filter = request.args.get('semester', '')

    query = """
        SELECT
            n.id_nilai,
            s.nis,
            s.nama_siswa,
            k.nama_kelas,
            m.nama_mapel,
            n.nilai_tugas,
            n.nilai_uts,
            n.nilai_uas,
            n.deskripsi,
            ROUND((n.nilai_tugas + n.nilai_uts + n.nilai_uas) / 3, 2) AS nilai_akhir,
            n.semester,
            n.tahun_ajaran
        FROM tb_nilai_sazkiya n
        JOIN tb_siswa_sazkiya s ON n.nis = s.nis
        JOIN tb_kelas_sazkiya k ON s.id_kelas = k.id_kelas
        JOIN tb_mapel_sazkiya m ON n.id_mapel = m.id_mapel
        WHERE 1=1
    """

    params = []

    if nis_filter:
        query += " AND s.nis = %s"
        params.append(nis_filter)
    if kelas_filter:
        query += " AND k.nama_kelas = %s"
        params.append(kelas_filter)
    if tahun_ajaran_filter:
        query += " AND n.tahun_ajaran = %s"
        params.append(tahun_ajaran_filter)
    if semester_filter:
        query += " AND n.semester = %s"
        params.append(semester_filter)

    query += " ORDER BY s.nama_siswa"

    cursor.execute(query, tuple(params))
    data = cursor.fetchall()

    cursor.execute("SELECT nis, nama_siswa FROM tb_siswa_sazkiya ORDER BY nama_siswa")
    siswa_list = cursor.fetchall()

    cursor.execute("SELECT nama_kelas FROM tb_kelas_sazkiya ORDER BY nama_kelas")
    kelas_list = cursor.fetchall()

    cursor.execute("SELECT DISTINCT tahun_ajaran FROM tb_nilai_sazkiya ORDER BY tahun_ajaran DESC")
    tahun_ajaran_list = cursor.fetchall()

    cursor.execute("SELECT DISTINCT semester FROM tb_nilai_sazkiya ORDER BY semester ASC")
    semester_list = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        'hasil_koneksi.html',
        siswa=data,
        siswa_list=siswa_list,
        kelas_list=kelas_list,
        tahun_ajaran_list=tahun_ajaran_list,
        semester_list=semester_list,
        nis_filter=nis_filter,
        kelas_filter=kelas_filter,
        tahun_ajaran_filter=tahun_ajaran_filter,
        semester_filter=semester_filter
    )

@app.route('/edit_nilai/<id_nilai>', methods=['GET', 'POST'])
def edit_nilai(id_nilai):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        id_mapel = request.form['id_mapel']
        nilai_tugas = request.form['nilai_tugas']
        nilai_uts = request.form['nilai_uts']
        nilai_uas = request.form['nilai_uas']
        semester = request.form['semester']
        tahun_ajaran = request.form['tahun_ajaran']

        query = """
        UPDATE tb_nilai_sazkiya SET
            id_mapel=%s,
            nilai_tugas=%s,
            nilai_uts=%s,
            nilai_uas=%s,
            semester=%s,
            tahun_ajaran=%s
        WHERE id_nilai=%s
        """

        cursor.execute(query, (
            id_mapel,
            nilai_tugas,
            nilai_uts,
            nilai_uas,
            semester,
            tahun_ajaran,
            id_nilai
        ))

        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for('index'))

    cursor.execute("""
        SELECT n.*, m.nama_mapel
        FROM tb_nilai_sazkiya n
        JOIN tb_mapel_sazkiya m ON n.id_mapel = m.id_mapel
        WHERE n.id_nilai=%s
    """, (id_nilai,))
    nilai = cursor.fetchone()

    cursor.execute("SELECT id_mapel, nama_mapel FROM tb_mapel_sazkiya")
    mapel = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('edit_nilai.html', nilai=nilai, mapel=mapel)

@app.route('/delete/<id_nilai>')
def delete_nilai(id_nilai):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM tb_nilai_sazkiya WHERE id_nilai=%s", (id_nilai,))
    conn.commit()

    cursor.close()
    conn.close()

    return redirect(url_for('index'))

@app.route('/tambah', methods=['GET', 'POST'])
def tambah_nilai():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST': 
        id_nilai = generate_id_nilai()
        nis = request.form['nis']
        id_mapel = request.form['id_mapel']
        nilai_tugas = request.form['nilai_tugas']
        nilai_uts = request.form['nilai_uts']
        nilai_uas = request.form['nilai_uas']
        semester = request.form['semester']
        tahun_ajaran = request.form['tahun_ajaran']
        deskripsi = request.form['deskripsi']

        query = """
            INSERT INTO tb_nilai_sazkiya
            (id_nilai, nis, id_mapel, nilai_tugas, nilai_uts, nilai_uas,
             semester, tahun_ajaran, deskripsi)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """
        cursor.execute(query, (
            id_nilai, nis, id_mapel,
            nilai_tugas, nilai_uts, nilai_uas,
            semester, tahun_ajaran, deskripsi
        ))
        conn.commit()

        cursor.close()
        conn.close()
        return redirect(url_for('index'))

    cursor.execute("SELECT nis, nama_siswa FROM tb_siswa_sazkiya")
    siswa = cursor.fetchall()

    cursor.execute("SELECT id_mapel, nama_mapel FROM tb_mapel_sazkiya")
    mapel = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('tambah_nilai.html', siswa=siswa, mapel=mapel)

@app.route('/cetak/<nis>')
def cetak_rapor(nis):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT s.nis, s.nama_siswa, k.nama_kelas,
               n.semester, n.tahun_ajaran
        FROM tb_siswa_sazkiya s
        JOIN tb_kelas_sazkiya k ON s.id_kelas = k.id_kelas
        JOIN tb_nilai_sazkiya n ON s.nis = n.nis
        WHERE s.nis = %s
        ORDER BY n.tahun_ajaran DESC, n.semester DESC
        LIMIT 1
    """, (nis,))
    siswa = cursor.fetchone()

    cursor.execute("""
        SELECT m.nama_mapel, n.nilai_tugas, n.nilai_uts, n.nilai_uas,
               ROUND((n.nilai_tugas + n.nilai_uts + n.nilai_uas)/3, 2) AS nilai_akhir,
               n.deskripsi
        FROM tb_nilai_sazkiya n
        JOIN tb_mapel_sazkiya m ON n.id_mapel = m.id_mapel
        WHERE n.nis = %s
    """, (nis,))
    nilai = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('cetak_rapor.html', siswa=siswa, nilai=nilai)

@app.route('/rapor/pdf/<nis>')
def cetak_rapor_pdf(nis):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT s.nis, s.nama_siswa, k.nama_kelas,
               n.semester, n.tahun_ajaran
        FROM tb_siswa_sazkiya s
        JOIN tb_kelas_sazkiya k ON s.id_kelas = k.id_kelas
        JOIN tb_nilai_sazkiya n ON s.nis = n.nis
        WHERE s.nis = %s
        ORDER BY n.tahun_ajaran DESC, n.semester DESC
        LIMIT 1
    """, (nis,))
    siswa = cursor.fetchone()

    cursor.execute("""
        SELECT m.nama_mapel, n.nilai_tugas, n.nilai_uts, n.nilai_uas,
               ROUND((n.nilai_tugas + n.nilai_uts + n.nilai_uas)/3,2) AS nilai_akhir,
               n.deskripsi
        FROM tb_nilai_sazkiya n
        JOIN tb_mapel_sazkiya m ON n.id_mapel = m.id_mapel
        WHERE n.nis = %s
    """, (nis,))
    nilai = cursor.fetchall()

    cursor.close()
    conn.close()

    pdf = PDF()
    pdf.add_page()
    pdf.set_font('Arial', '', 10)

    pdf.cell(0, 8, f"NIS          : {siswa['nis']}", ln=True)
    pdf.cell(0, 8, f"Nama         : {siswa['nama_siswa']}", ln=True)
    pdf.cell(0, 8, f"Kelas        : {siswa['nama_kelas']}", ln=True)
    pdf.cell(0, 8, f"Semester     : {siswa['semester']}", ln=True)
    pdf.cell(0, 8, f"Tahun Ajaran : {siswa['tahun_ajaran']}", ln=True)
    pdf.ln(5)

    pdf.cell(10, 8, "No", 1)
    pdf.cell(45, 8, "Mata Pelajaran", 1)
    pdf.cell(15, 8, "Tugas", 1)
    pdf.cell(15, 8, "UTS", 1)
    pdf.cell(15, 8, "UAS", 1)
    pdf.cell(20, 8, "Akhir", 1)
    pdf.cell(0, 8, "Deskripsi", 1, ln=True)

    for i, n in enumerate(nilai, start=1):
        pdf.cell(10, 8, str(i), 1)
        pdf.cell(45, 8, n['nama_mapel'], 1)
        pdf.cell(15, 8, str(n['nilai_tugas']), 1)
        pdf.cell(15, 8, str(n['nilai_uts']), 1)
        pdf.cell(15, 8, str(n['nilai_uas']), 1)
        pdf.cell(20, 8, str(n['nilai_akhir']), 1)
        pdf.cell(0, 8, n['deskripsi'][:40], 1, ln=True)

    return send_file(
        BytesIO(pdf.output(dest='S')),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f'rapor_{nis}.pdf'
    )

if __name__ == '__main__':
    app.run(debug=True)