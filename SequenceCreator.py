import pandas as pd
from Utils import get_formated_date
import random
import copy

class SequenceCreator:

    def __init__(self):
        self.barcodes = []
        self.positions_on_plate = []
        self.plate_id = None


    def read_robot_file(self, plate_id, file_path):
        """
        Read the file created by the OT-2 and store the relevent info in memory.

        :param file_path: A string corresponding to the file to read.
        """
        df = pd.read_csv(file_path, sep=",", header=0)
        barcodes = df["Sample Name"]
        positions_on_plate = df["Vial Position"]
        print(barcodes)
        #if not 0 < len(self.barcodes) <= 96:
        #    raise ValueError("There should be between 1 and 96 samples on plate")
        self.barcodes = barcodes
        self.positions_on_plate = positions_on_plate
        self.plate_id = plate_id

    def load_plate_information(self, barcodes, positions, plate_id):
        """
        Load the barcodes and position in case this information is available elsewhere (ex: DB)

        :param: barcodes: a list of barcodes
        :param positions: a list of position.
        """
        if not (len(barcodes) == len(positions)):
            raise ValueError("Length should be identicals")
        
        if not 0 < len(barcodes) <= 96:
            raise ValueError("There should be between 1 and 96 samples on plate")

        self.barcodes = barcodes
        self.positions_on_plate = positions
        self.plate_id = plate_id


    def convert_to_well_position(self, numerical_position, waters=False):
        """
        Converts a numerical position (1-96, column wise) to a standard well position (e.g., A1, H12).

        :param numerical_position: An integer from 1 to 96.
        :return: The well position as a string (e.g., "C5").
        """
        if not 1 <= numerical_position <= 96:
            error_message = f"Position must be between 1 and 96. Received {numerical_position}"
            raise ValueError(error_message)
        rows = "ABCDEFGH"
        pos_zero_based = numerical_position - 1
        row_letter = rows[pos_zero_based % 8]
        col_number = (pos_zero_based // 8) + 1
        if waters:
            return f"{row_letter},{col_number}"
        else:
            return f"{row_letter}{col_number}"
    

    def generate_sequence_thermo(self, instrument_method, data_file_path, mode, ionisation, nist=False):
        seq = "Bracket Type=4,\n"
        seq += "Sample Type,File Name,Sample ID,Path,Instrument Method,Position,Inj Vol,Sample Name,\n"
        blk_count = 1
        qc_intra_count = 1
        qc_inter_count = 1
        
        #What to do when plate is not full?
        blk_position = max(self.positions_on_plate)-1 # Blank is in one before last position of the plate
        qc_inter_position = max(self.positions_on_plate) # QCinter is in the last position of the plate
        qc_intra_position = 94 # QCintra is in a vial
        blk_solv = 93 # TODO: Add injection of this sample at the begining and the end.

        samples_index = random.sample(range(0,88),88) # Not ideal because it includes QC, NIST and blanks
        random.shuffle(samples_index)

        sample_file_name = f"{get_formated_date()}_{self.plate_id}_Blank_{mode}_{ionisation}_{str(blk_count).zfill(2)}"
        blk_count += 1
        seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(blk_solv)},2,,\n" 

        # Add 3 leading blanks
        for i in range(1,3):
            sample_file_name = f"{get_formated_date()}_{self.plate_id}_Blank_{mode}_{ionisation}_{str(blk_count).zfill(2)}"
            blk_count += 1
            seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(blk_position)},2,,\n" 

        # Add 4 QC intra
        for i in range(1,5): 
            sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCintra_{mode}_{ionisation}_{str(qc_intra_count).zfill(2)}"
            qc_intra_count += 1
            seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(qc_intra_position)},2,,\n" 
        
        sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCintra_{mode}_{ionisation}_{str(qc_intra_count).zfill(2)}"
        qc_intra_count += 1
        seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(qc_intra_position)},2,,\n" 

        sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCinter_{mode}_{ionisation}_{str(qc_inter_count).zfill(2)}"
        qc_inter_count += 1
        seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(qc_inter_position)},2,,\n"

        start = 0
        if nist:
            for nist_type in [["NIST1950", 89], ["NIST8231-1", 90], ["NIST8231-2", 91], ["NIST8231-3",92]]:
                sample_file_name = f"{get_formated_date()}_{self.plate_id}_{nist_type[0]}_{mode}_{ionisation}_001"
                seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(nist_type[1])},2,,\n"
            start = 4
            
        
        for i, position in enumerate(samples_index, start):
            if i%10 == 0:
                sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCintra_{mode}_{ionisation}_{str(qc_intra_count).zfill(2)}"
                qc_intra_count += 1
                seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(qc_intra_position)},2,,\n" 

                sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCinter_{mode}_{ionisation}_{str(qc_inter_count).zfill(2)}"
                qc_inter_count += 1
                seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(qc_inter_position)},2,,\n"
            
            sample_file_name = f"{get_formated_date()}_{self.plate_id}_{self.barcodes[position]}_{mode}_{ionisation}_01"
            seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(self.positions_on_plate[position])},2,,\n"


        if nist:
            for nist_type in [["NIST1950", 89], ["NIST8231-1", 90], ["NIST8231-2", 91], ["NIST8231-3",92]]:
                sample_file_name = f"{get_formated_date()}_{self.plate_id}_{nist_type[0]}_{mode}_{ionisation}_002"
                seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(nist_type[1])},2,,\n"

        # Add one last QC injection at the end.
        sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCintra_{mode}_{ionisation}_{str(qc_intra_count).zfill(2)}"
        qc_intra_count += 1
        seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(qc_intra_position)},2,,\n" 

        sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCinter_{mode}_{ionisation}_{str(qc_inter_count).zfill(2)}"
        qc_inter_count += 1
        seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(qc_inter_position)},2,,\n"        

        # Add 2 blanks at the end
        sample_file_name = f"{get_formated_date()}_{self.plate_id}_Blank_{mode}_{ionisation}_{str(blk_count).zfill(2)}"
        blk_count += 1
        seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(blk_position)},2,,\n" 

        sample_file_name = f"{get_formated_date()}_{self.plate_id}_Blank_{mode}_{ionisation}_{str(blk_count).zfill(2)}"
        blk_count += 1
        seq += f"Unknown,{sample_file_name},,{data_file_path},{instrument_method},R:{self.convert_to_well_position(blk_solv)},2,,\n" 

        return seq

    def generate_sequence_Waters(self, ms_method_file, ms_tune_file, inlet_file, mode, ionisation, nist=False):
        seq = "File Name;File Text;MS File;MS Tune File;Inlet File;Bottle;Inject Volume\n"
        blk_count = 1
        qc_intra_count = 1
        qc_inter_count = 1

        #What to do when plate is not full?
        blk_position = max(self.positions_on_plate)-1 # Blank is in one before last position of the plate
        qc_inter_position = max(self.positions_on_plate) # QCinter is in the last position of the plate
        qc_intra_position = 94 # QCintra is in a vial
        blk_solv = 93 # TODO: Add injection of this sample at the begining and the end.

        # Randomize samples positions 
        samples_index = random.sample(range(0,88),88) # Not ideal because it includes QC, NIST and blanks
        random.shuffle(samples_index)

        # Add 3 leading blanks
        sample_file_name = f"{get_formated_date()}_{self.plate_id}_Blank_{mode}_{ionisation}_{str(blk_count).zfill(2)}"
        sample_text = f"Blank solv"
        blk_count += 1
        seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(blk_solv, waters=True)};2\n"

        for i in range(1,3):
            sample_file_name = f"{get_formated_date()}_{self.plate_id}_Blank_{mode}_{ionisation}_{str(blk_count).zfill(2)}"
            sample_text = f"Blank + IS"
            blk_count += 1
            seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(blk_position, waters=True)};2\n"

        # Add 4 QC intra
        for i in range(1,5): 
            sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCintra_{mode}_{ionisation}_{str(qc_intra_count).zfill(2)}"
            sample_text = f"QC Intra - Stab"
            qc_intra_count += 1
            seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(qc_intra_position, waters=True)};2\n"

        sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCintra_{mode}_{ionisation}_{str(qc_intra_count).zfill(2)}"
        sample_text = "QC Intra"
        qc_intra_count += 1
        seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(qc_intra_position, waters=True)};2\n" 

        sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCinter_{mode}_{ionisation}_{str(qc_inter_count).zfill(2)}"
        qc_inter_count += 1
        sample_text = "QC Inter"
        seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(qc_inter_position, waters=True)};2\n"

        start=0
        # Add NIST samples
        if nist:
            for nist_type in [["NIST1950", 89], ["NIST8231-1", 90], ["NIST8231-2", 91], ["NIST8231-3",92]]:
                sample_file_name = f"{get_formated_date()}_{self.plate_id}_{nist_type[0]}_{mode}_{ionisation}_01"
                sample_text = nist_type[0]
                seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(nist_type[1], waters=True)};2\n"
            start = 4
        
        for i, position in enumerate(samples_index, start=start):
            if i%10 == 0:
                sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCintra_{mode}_{ionisation}_{str(qc_intra_count).zfill(2)}"
                sample_text = "QC Intra"
                qc_intra_count += 1
                seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(qc_intra_position, waters=True)};2\n" 

                sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCinter_{mode}_{ionisation}_{str(qc_inter_count).zfill(2)}"
                qc_inter_count += 1
                sample_text = "QC Inter"
                seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(qc_inter_position, waters=True)};2\n"
            
            sample_file_name = f"{get_formated_date()}_{self.plate_id}_{self.barcodes[position]}_{mode}_{ionisation}_01"
            sample_text = f"{self.barcodes[position]} {mode} {ionisation}"
            seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(self.positions_on_plate[position], waters=True)};2\n"

        if nist:
            for nist_type in [["NIST1950", 89], ["NIST8231-1", 90], ["NIST8231-2", 91], ["NIST8231-3",92]]:
                sample_file_name = f"{get_formated_date()}_{self.plate_id}_{nist_type[0]}_{mode}_{ionisation}_02"
                sample_text = nist_type[0]
                seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(nist_type[1], waters=True)};2\n"

        # Add one last QC injection at the end.
        sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCintra_{mode}_{ionisation}_{str(qc_intra_count).zfill(2)}"
        qc_intra_count += 1
        sample_text = "QC Intra"
        seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(qc_intra_position, waters=True)};2\n"  

        sample_file_name = f"{get_formated_date()}_{self.plate_id}_QCinter_{mode}_{ionisation}_{str(qc_inter_count).zfill(2)}"
        qc_inter_count += 1
        sample_text = "QC Inter"
        seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(qc_inter_position, waters=True)};2\n"


        
        # Add 2 blanks at the end
        sample_file_name = f"{get_formated_date()}_{self.plate_id}_Blank_{mode}_{ionisation}_{str(blk_count).zfill(2)}"
        blk_count += 1
        sample_text = "Blk + IS"
        seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(blk_position, waters=True)};2\n"
        
        sample_file_name = f"{get_formated_date()}_{self.plate_id}_Blank_{mode}_{ionisation}_{str(blk_count).zfill(2)}"
        blk_count += 1
        sample_text = "Blk solv"
        seq += f"{sample_file_name};{sample_text};{ms_method_file};{ms_tune_file};{inlet_file};1:{self.convert_to_well_position(blk_solv, waters=True)};2\n"

        return seq

if __name__ == '__main__':
    sc= SequenceCreator()
    sc.read_robot_file(plate_id="PLCart-002", file_path="Exemples\\2025-09-16_11.12.36_( )_( ).csv")
    #sc.load_plate_information(["S"+str(i) for i in range(1,95)], [i for i in range(1,95)], "PLCart-001")
    print(sc.barcodes)
    with open("PLCart-002_Lipido_both.csv", 'w') as fo:
        #fo.write(sc.generate_sequence_Waters("MS_METHOD", "MS_TUNE_FILE", "INLET_FILE", "RPLC", "pos", nist=True))
        fo.write(sc.generate_sequence_thermo("INSTRUMENT_METHOD", "DATA_PATH", "lipido", "polSwitch", nist=True))