from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from pharmacy.models import Medicine


SAMPLE_MEDICINES = [
    {
        'name': 'Amoxicillin 500mg',
        'category': 'Antibiotic',
        'manufacturer': 'Pfizer Laboratories',
        'description': 'Broad-spectrum penicillin antibiotic for bacterial respiratory and ear infections.',
        'batch_number': 'AMX-2026-001',
        'quantity': 250,
        'unit_price': Decimal('15.50'),
        'minimum_stock_level': 20,
    },
    {
        'name': 'Paracetamol 650mg',
        'category': 'Analgesic / Antipyretic',
        'manufacturer': 'GSK Healthcare',
        'description': 'Effective pain reliever and fever reducer.',
        'batch_number': 'PCM-2026-042',
        'quantity': 500,
        'unit_price': Decimal('5.00'),
        'minimum_stock_level': 50,
    },
    {
        'name': 'Azithromycin 500mg',
        'category': 'Antibiotic',
        'manufacturer': 'Cipla Pharma',
        'description': 'Macrolide antibiotic used for treatment of throat, chest and skin infections.',
        'batch_number': 'AZI-2026-108',
        'quantity': 180,
        'unit_price': Decimal('28.00'),
        'minimum_stock_level': 15,
    },
    {
        'name': 'Metformin 500mg',
        'category': 'Antidiabetic',
        'manufacturer': 'Merck KGaA',
        'description': 'First-line medication for the treatment of type 2 diabetes mellitus.',
        'batch_number': 'MET-2026-215',
        'quantity': 350,
        'unit_price': Decimal('8.75'),
        'minimum_stock_level': 30,
    },
    {
        'name': 'Atorvastatin 20mg',
        'category': 'Cardiovascular / Statin',
        'manufacturer': 'Novartis',
        'description': 'Lipid-lowering medication used to prevent cardiovascular disease.',
        'batch_number': 'ATV-2026-091',
        'quantity': 220,
        'unit_price': Decimal('22.00'),
        'minimum_stock_level': 25,
    },
    {
        'name': 'Cetirizine 10mg',
        'category': 'Antihistamine',
        'manufacturer': 'Sun Pharma',
        'description': 'Second-generation antihistamine used in the treatment of allergies, hay fever and hives.',
        'batch_number': 'CTZ-2026-077',
        'quantity': 400,
        'unit_price': Decimal('6.50'),
        'minimum_stock_level': 40,
    },
    {
        'name': 'Omeprazole 20mg',
        'category': 'Antacid / PPI',
        'manufacturer': 'AstraZeneca',
        'description': 'Proton pump inhibitor used to treat gastroesophageal reflux disease (GERD) and ulcers.',
        'batch_number': 'OMP-2026-304',
        'quantity': 300,
        'unit_price': Decimal('12.00'),
        'minimum_stock_level': 30,
    },
    {
        'name': 'Ibuprofen 400mg',
        'category': 'NSAID',
        'manufacturer': 'Abbott Laboratories',
        'description': 'Nonsteroidal anti-inflammatory drug used for treating pain, fever, and inflammation.',
        'batch_number': 'IBU-2026-512',
        'quantity': 450,
        'unit_price': Decimal('7.25'),
        'minimum_stock_level': 35,
    },
]


class Command(BaseCommand):
    help = "Seeds standard hospital pharmacy medicines for electronic prescription creation"

    def handle(self, *args, **options):
        one_year_later = date.today() + timedelta(days=365)
        created_count = 0

        for item in SAMPLE_MEDICINES:
            med, created = Medicine.objects.get_or_create(
                batch_number=item['batch_number'],
                defaults={
                    'name': item['name'],
                    'category': item['category'],
                    'manufacturer': item['manufacturer'],
                    'description': item['description'],
                    'quantity': item['quantity'],
                    'unit_price': item['unit_price'],
                    'minimum_stock_level': item['minimum_stock_level'],
                    'expiry_date': one_year_later,
                }
            )
            if created:
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(f"Successfully seeded {created_count} hospital pharmacy medicines (Total: {Medicine.objects.count()}).")
        )
