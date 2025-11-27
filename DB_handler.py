import sqlite3
import json
from Utils import get_formated_date
import pandas as pd



class DB_handler:
    def __init__(self, db_file):
        """
        Initializes the LIMS system by connecting to the database
        and creating tables if they don't exist.
        
        :param db_file: Path to the SQLite database file.
        """
        self.conn = self._create_connection(db_file)
        if self.conn:
            # Enable foreign key support
            self.conn.execute("PRAGMA foreign_keys = ON")
            self._create_tables()

    def _create_connection(self, db_file):
        """ Create a database connection to a SQLite database """
        conn = None
        try:
            conn = sqlite3.connect(db_file)
            print(f"Connected to {db_file}, SQLite version: {sqlite3.sqlite_version}")
            return conn
        except sqlite3.Error as e:
            print(e)
        return conn
     
    def _create_tables(self):
        sql_commands = [
            """
            CREATE TABLE IF NOT EXISTS PROJECTS (
                project_id TEXT PRIMARY KEY
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS PLATES_DESIGN (
                plate_scheme_id INTEGER NOT NULL,
                project_id TEXT NOT NULL,
                creation_date TEXT NOT NULL,
                PRIMARY KEY(project_id, plate_scheme_id),
                FOREIGN KEY(project_id) REFERENCES PROJECTS(project_id)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS SAMPLES (
                plate_scheme_id INTEGER NOT NULL,
                project_id TEXT NOT NULL,
                sample_bc INTEGER NOT NULL,
                position INTEGER NOT NULL,
                metadata TEXT, 
                PRIMARY KEY(project_id, plate_scheme_id, sample_bc),
                FOREIGN KEY(project_id, plate_scheme_id) REFERENCES PLATES_DESIGN(project_id, plate_scheme_id)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS INJECTION_PLATES (
                plate_scheme_id INTEGER NOT NULL,
                project_id TEXT NOT NULL,
                injection_type TEXT NOT NULL,
                PRIMARY KEY(project_id, plate_scheme_id, injection_type),
                FOREIGN KEY(project_id, plate_scheme_id) REFERENCES PLATES_DESIGN(project_id, plate_scheme_id)
            );
            """
        ]
        try:
            cursor = self.conn.cursor()
            for statement in sql_commands:
                cursor.execute(statement)
            self.conn.commit()
        except sqlite3.Error as e:
            print(f"Error creating tables: {e}")


    def add_project(self, project_id):
        """Add a new project to the PROJECTS table if it doesn't exist."""
        if len(project_id) > 10:
            raise ValueError("Project ID is limited to 10 caracters")
        sql = "INSERT OR IGNORE INTO PROJECTS(project_id) VALUES(?)"
        return self.execute_sql(sql, (project_id,))

    def add_new_plate_from_ot2(self, project_name, source_file):
        """
        Read the file created by the OT-2 and store the relevent info in methe database.

        :param project_name: A string corresponding to the project name. 6 caracters.
        :param file_path: A string corresponding to the file to read.
        """
        df = pd.read_csv(source_file, sep=",", header=0)
        
        #Validate that the columns are there
        required_cols = {"Sample Name", "Vial Position"}
        if not required_cols.issubset(df.columns):
            raise ValueError(f"Missing required columns: {required_cols - set(df.columns)}")
        
        sample_barcodes = df["Sample Name"]
        positions_on_plate = df["Vial Position"]
        if not 0 < len(sample_barcodes) <= 96:
            raise ValueError("There should be between 1 and 96 samples on plate")
        if len(project_name) > 10:
            raise ValueError("Project name is limited to 10 caracters")
        #File is considered valid. Let's collect the info required to add the plate to the db.
        
        current_scheme_number = self.get_number_of_plates() + 1

        formatted_scheme_number = self._format_plate_id(current_scheme_number)
        project_id = project_name
        self.add_project(project_id)
        self.add_plate_design(project_id=project_id, plate_scheme_id=current_scheme_number)

        for injection_type in ["Hilic", "RPLC", "Lipido", "Bkp20", "Bkp50-1", "Bkp50-2"]:
            self.add_injection_plate(project_id=project_id, plate_scheme_id=current_scheme_number, injection_type=injection_type)
        #    

        for i, bc in enumerate(sample_barcodes):
            self.add_sample(project_id=project_id,
                            plate_scheme_id=current_scheme_number,
                            sample_bc=bc,
                            position=int(positions_on_plate[i]))
            
        self.conn.commit()
        return formatted_scheme_number

    def get_all_projects(self):
        sql = "SELECT project_id FROM PROJECTS"
        cursor = self.conn.cursor()
        cursor.execute(sql)
        return [row[0] for row in cursor.fetchall()]
    
    def get_plate_schemes_by_project(self, project_id):
        """
        Retrieve all distinct plate_scheme_id values linked to a specific project.

        Args:
            project_id (str): The project identifier (e.g., 'PLCart').

        Returns:
            list: A list of plate_scheme_id strings (e.g., ['0001', '0002', '0003']).
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT DISTINCT plate_scheme_id
                FROM PLATES_DESIGN
                WHERE project_id = ?
                ORDER BY plate_scheme_id ASC
            """, (project_id,))
            rows = cursor.fetchall()
            return [r[0] for r in rows]
        except Exception as e:
            print(f"[DB ERROR] get_plate_schemes_by_project: {e}")
            return []


    def get_injection_plates_bc(self, project_id, plate_scheme_id):
        sql = """
            SELECT injection_type
            FROM INJECTION_PLATES
            WHERE project_id = ? AND plate_scheme_id = ?
        """
        cursor = self.conn.cursor()
        cursor.execute(sql, (project_id, plate_scheme_id))
        rows = cursor.fetchall()
        formatted_id = self._format_plate_id(plate_scheme_id)
        injection_plates_bc = [f"{project_id}-{formatted_id}-{row[0]}" for row in rows]
        return injection_plates_bc

    def get_number_of_plates(self):
        sql_querry = "select max(plate_scheme_id) from PLATES_DESIGN"

        cursor = self.conn.cursor()
        cursor.execute(sql_querry)
        n = cursor.fetchone()
        n = n[0]
        if n is None:
            n = 0
        return n
    

    def get_samples_for_plate(self, project_id, plate_scheme_id):
        """
        Retrieve all samples (barcode + position) associated with a specific
        project and plate scheme.

        :param project_id: The project identifier (string)
        :param plate_scheme_id: The plate scheme identifier (string or int)
        :return: A list of tuples [(sample_bc, position), ...]
        """
        sql = """
            SELECT sample_bc, position 
            FROM SAMPLES
            WHERE project_id = ? AND plate_scheme_id = ?
            ORDER BY position ASC;
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute(sql, (project_id, plate_scheme_id))
            rows = cursor.fetchall()
            if not rows:
                print(f"No samples found for project {project_id} and plate {plate_scheme_id}")
            return rows
        except sqlite3.Error as e:
            print(f"Database error in get_samples_for_plate: {e}")
            return []

    def execute_sql(self, sql, params=()):
        """A helper method to execute SQL commands."""
        try:
            cursor = self.conn.cursor()
            cursor.execute(sql, params)
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError as e:
            # Handle expected errors like duplicate keys gracefully
            print(f"Skipped duplicate entry: {e}")
            return None
        except sqlite3.Error as e:
            print(f"SQL execution error: {e}")
            return None
        
    def add_plate_design(self, project_id, plate_scheme_id):
        creation_date = get_formated_date()
        sql = "INSERT INTO PLATES_DESIGN(project_id, plate_scheme_id, creation_date) VALUES(?, ?, ?)"
        return self.execute_sql(sql, (project_id, plate_scheme_id, creation_date))

    def add_sample(self, project_id, plate_scheme_id, sample_bc, position, metadata_dict=None):
        metadata_json = json.dumps(metadata_dict) if metadata_dict else "{}"
        sql = "INSERT INTO SAMPLES(project_id, plate_scheme_id, sample_bc, position, metadata) VALUES(?, ?, ?, ?, ?)"
        return self.execute_sql(sql, (project_id, plate_scheme_id, sample_bc, position, metadata_json))

    def add_injection_plate(self, project_id, plate_scheme_id, injection_type):
        sql = "INSERT INTO INJECTION_PLATES(project_id, plate_scheme_id, injection_type) VALUES(?, ?, ?)"
        return self.execute_sql(sql, (project_id, plate_scheme_id, injection_type))

    def _format_plate_id(self, plate_id):
        """Format a plate_scheme_id as a 4-digit string."""
        return f"{int(plate_id):04d}"


    def find_samples(self, barcode=None, project=None, plate_scheme_id=None):
        cur = self.conn.cursor()

        # ---- Base query ----
        query = """
            SELECT sample_bc, plate_scheme_id, project_id, position
            FROM SAMPLES
            WHERE 1=1
        """

        params = []

        # filters
        if barcode:
            query += " AND sample_bc LIKE ?"
            params.append(f"%{barcode}%")

        if project:
            query += " AND project_id = ?"
            params.append(project)

        if plate_scheme_id:
            # Normalize plate scheme (e.g., “0003” or “PLCart-0003”)
            if "-" in plate_scheme_id:
                clean_id = plate_scheme_id.split("-")[-1]
            else:
                clean_id = plate_scheme_id
            query += " AND plate_scheme_id = ?"
            params.append(clean_id.zfill(4))

        query += " ORDER BY plate_scheme_id, position;"

        print(query)
        try:
            cur.execute(query, params)
            results = cur.fetchall()
            return results
        except Exception as e:
            print(f"ERROR find_samples: {e}")
            return []
        
    def remove_plate_scheme(self, project_id, plate_scheme_id):
        """
        Removes a plate scheme and all related entries (samples, injection plates) from the database.

        :param project_id: Project identifier (string)
        :param plate_scheme_id: 4-character plate scheme ID (e.g., '0003')
        :return: True if successful, False otherwise
        """
        try:
            cursor = self.conn.cursor()

            # Check if plate exists first
            cursor.execute("""
                SELECT 1 FROM PLATES_DESIGN 
                WHERE project_id = ? AND plate_scheme_id = ?;
            """, (project_id, plate_scheme_id))
            exists = cursor.fetchone()
            if not exists:
                print(f"No plate found for project '{project_id}' with scheme '{plate_scheme_id}'")
                return False

            # Delete children first (foreign key protection)
            cursor.execute("""
                DELETE FROM SAMPLES 
                WHERE project_id = ? AND plate_scheme_id = ?;
            """, (project_id, plate_scheme_id))

            cursor.execute("""
                DELETE FROM INJECTION_PLATES 
                WHERE project_id = ? AND plate_scheme_id = ?;
            """, (project_id, plate_scheme_id))

            # Then delete the plate design itself
            cursor.execute("""
                DELETE FROM PLATES_DESIGN 
                WHERE project_id = ? AND plate_scheme_id = ?;
            """, (project_id, plate_scheme_id))

            self.conn.commit()
            print(f"Plate scheme {plate_scheme_id} from project {project_id} successfully deleted.")
            return True

        except sqlite3.Error as e:
            print(f"Error deleting plate scheme {plate_scheme_id}: {e}")
            self.conn.rollback()
            return False


if __name__ == '__main__':
    #Do some tests!
    def populate_with_test_data(db):
        """Adds a set of test records to the database."""
        print("\n--- Populating Database with Test Data ---")
        
        # 1. Define identifiers for our test plate
        project = "PROJ-ALPHA"
        scheme = 1
        
        # 2. Add the parent plate design
        db.add_plate_design(project, scheme, "test_data_generation_script.py")
        db.add_injection_plate(project, scheme, "HILIC-POS")

        # 3. Add 96 samples for this plate
        print(f"Adding 96 samples for {project}, Scheme {scheme}...")
        for i in range(1, 97):
            sample_barcode = 11000 + i
            position = i
            
            # Assign different metadata based on position
            if 1 <= i <= 12:
                metadata = {"type": "QC", "concentration": "1x"}
            elif 13 <= i <= 48:
                metadata = {"type": "Control", "group": "A"}
            else:
                metadata = {"type": "Test", "group": "B"}

            db.add_sample(project, scheme, sample_barcode, position, metadata)
        print("Population complete.")
    
    db = DB_handler("Test_db.sqlite")
    populate_with_test_data(db)
    print(db.get_number_of_plates())